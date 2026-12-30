import { expect, it } from 'vitest'

// The class list of the model. The frontend must know exactly these classes.
import classList from '../../../../ml/steel_defects/classes.py?raw'
import {
  DISPOSITION_PATHS,
  distinctClasses,
  GUIDANCE,
  GUIDANCE_VERSION,
  GUIDANCE_WARNING,
  guidanceFor,
  INITIAL_DISPOSITION,
  intentionalFeatureText,
  UNKNOWN_CLASS_GUIDANCE,
} from './guidance'

const labels = [...classList.matchAll(/DefectClass\(\d+, "[^"]+", "([^"]+)"\)/g)].map(
  ([, label = '']) => label,
)
const texts = [...Object.values(GUIDANCE), UNKNOWN_CLASS_GUIDANCE].flatMap((item) =>
  Object.values(item).filter((value) => typeof value === 'string'),
)

it('covers exactly the ten classes of the model', () => {
  expect(labels).toHaveLength(10)
  expect(Object.keys(GUIDANCE).toSorted()).toEqual(labels.toSorted())
  expect(GUIDANCE_VERSION).toMatch(/^\d+\.\d+\.\d+$/)
})

it.each(labels)('gives complete guidance for %s', (label) => {
  const guidance = guidanceFor(label)
  expect(guidance).not.toBe(UNKNOWN_CLASS_GUIDANCE)
  for (const value of Object.values(guidance)) expect(value).not.toBe('')
})

it.each(['Scratch', '', 'toString', 'weld line'])(
  'sends the unknown class "%s" to a person instead of guessing',
  (label) => {
    expect(guidanceFor(label)).toBe(UNKNOWN_CLASS_GUIDANCE)
    expect(guidanceFor(label).nextStep).toContain('qualified person')
  },
)

it('treats only punching holes and weld lines as possibly intentional', () => {
  expect(labels.filter((label) => guidanceFor(label).mayBeIntentional)).toEqual([
    'Punching hole',
    'Weld line',
  ])
  expect(intentionalFeatureText(guidanceFor('Weld line'))).toMatch(/^Possibly\./)
  expect(guidanceFor('Punching hole').description).toContain('intentional manufacturing feature')
  expect(guidanceFor('Punching hole').nextStep).toContain('engineering drawing')
  expect(guidanceFor('Punching hole').limitations).toContain('no reason for rejection')
  expect(guidanceFor('Weld line').description).toContain('may be normal')
  expect(guidanceFor('Weld line').limitations).toContain('neither a defect nor a weld failure')
})

it('never tells anybody to accept, reject or scrap a part', () => {
  for (const text of texts) {
    expect(text).not.toMatch(/\b(accept|approve|release|reject|scrap|discard)\b/i)
  }
  expect(INITIAL_DISPOSITION).toBe('Hold for qualified human review')
  // Every path that ends the inspection names its condition.
  expect(DISPOSITION_PATHS).toEqual([
    expect.stringMatching(/^Accept as-is, after verification/),
    expect.stringMatching(/^Rework under an approved procedure/),
    expect.stringMatching(/^Further inspection/),
    expect.stringMatching(/^Reject or scrap, after authorized confirmation/),
  ])
  expect(GUIDANCE_WARNING).toContain('makes the decision and may disagree')
})

it('invents no sizes, standards, severity levels, causes or promises', () => {
  for (const text of texts) {
    expect(text).not.toMatch(/\d/)
    expect(text).not.toMatch(/\b(mm|millimet\w+|microns?|ISO|ASTM|EN|DIN)\b/)
    expect(text).not.toMatch(/\b(severe|severity|critical|minor|major|harmless)\b/i)
    expect(text).not.toMatch(/\b(caused by|because of|due to|guarantee\w*|safe)\b/i)
  }
})

it('lists every class once, in the order of the findings', () => {
  const classes = ['Crease', 'Oil spot', 'Crease'].map((class_label) => ({ class_label }))
  expect(distinctClasses(classes)).toEqual(['Crease', 'Oil spot'])
})
