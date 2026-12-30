/**
 * The advisory rule set: preliminary inspection guidance for each defect class.
 *
 * This is general guidance, not a validated repair procedure. It must never contain root causes,
 * severity levels, permitted sizes, material standards or a decision about a part.
 *
 * Change GUIDANCE_VERSION together with every change of the content. Reports print it.
 */
export const GUIDANCE_VERSION = '1.0.1'

export interface Guidance {
  /** What the class looks like. Not why it exists. */
  description: string
  examine: string
  nextStep: string
  correctiveCategory: string
  escalation: string
  limitations: string
  /** The feature can be a planned part of the product, so it is not automatically a defect. */
  mayBeIntentional: boolean
}

const DEPTH_UNKNOWN = 'The image shows neither the depth nor the condition of the material below.'

/** The keys are the English class names of GC10-DET, as the model package reports them. */
export const GUIDANCE: Readonly<Record<string, Guidance>> = {
  'Waist folding': {
    description: 'A visible fold in the steel strip.',
    examine: 'Geometry, extent and depth of the fold.',
    nextStep:
      'Measure the fold with a suitable method and compare it with the acceptance criteria of the product.',
    correctiveCategory: 'Decided by quality engineering. No standard correction is suggested.',
    escalation: 'Always refer the disposition to quality engineering.',
    limitations: DEPTH_UNKNOWN,
    mayBeIntentional: false,
  },
  'Punching hole': {
    description:
      'A punched hole in the steel. The dataset lists it, but it may be an intentional manufacturing feature.',
    examine: 'Whether the hole, its position and its shape are planned.',
    nextStep: 'Verify the hole against the engineering drawing and the process specification.',
    correctiveCategory: 'None if the hole is planned. Otherwise decided by engineering.',
    escalation: 'The drawing or specification does not show the hole, or it differs from them.',
    limitations: 'The model cannot know whether a hole is planned. It is no reason for rejection.',
    mayBeIntentional: true,
  },
  'Weld line': {
    description:
      'A weld seam that joins the steel. It is a detected production feature and may be normal.',
    examine: 'Whether a weld is planned at this position.',
    nextStep:
      'Compare the weld line with the manufacturing process and the applicable product specifications.',
    correctiveCategory: 'None if the weld is planned. Otherwise decided by engineering.',
    escalation: 'No weld is planned here, or the seam looks abnormal to a qualified person.',
    limitations:
      'The model only recognizes the seam. It does not assess the weld, so this is neither a defect nor a weld failure by itself.',
    mayBeIntentional: true,
  },
  'Crescent gap': {
    description: 'A crescent-shaped gap, usually at the edge of the steel.',
    examine: 'Extent and physical dimensions of the gap.',
    nextStep: 'Measure the gap with a suitable measurement method.',
    correctiveCategory: 'Decided by engineering after the measurement.',
    escalation: 'Always escalate for an engineering assessment.',
    limitations: 'The size in pixels is not a physical dimension.',
    mayBeIntentional: false,
  },
  'Water spot': {
    description: 'An area that looks like a mark left by water.',
    examine:
      'Whether the appearance is removable surface contamination or a persistent change of the material.',
    nextStep:
      'Clean and photograph the area again, but only if an approved cleaning method is available.',
    correctiveCategory: 'Approved cleaning and a new inspection.',
    escalation: 'The appearance remains after approved cleaning, or no approved method exists.',
    limitations: 'The image alone cannot distinguish contamination from altered material.',
    mayBeIntentional: false,
  },
  'Oil spot': {
    description: 'An area that looks like oil on the surface.',
    examine: 'Whether the spot is removable surface contamination.',
    nextStep: 'Use an approved cleaning method, then inspect the area again.',
    correctiveCategory: 'Approved cleaning and a new inspection.',
    escalation: 'An abnormality remains after approved cleaning.',
    limitations: 'The image alone cannot show what the spot consists of or what lies below it.',
    mayBeIntentional: false,
  },
  'Silk spot': {
    description: 'A streaked or wavy area on the surface.',
    examine: 'The surface under suitable lighting and magnification.',
    nextStep: 'Inspect the area with suitable lighting and magnification.',
    correctiveCategory: 'Decided after further quality inspection.',
    escalation: 'The appearance cannot be explained. Request a further quality inspection.',
    limitations: 'The appearance depends strongly on lighting and camera angle.',
    mayBeIntentional: false,
  },
  Inclusion: {
    description: 'An area that looks like foreign material in the steel.',
    examine: 'Extent and depth, with an appropriate approved examination method.',
    nextStep: 'Hold the part for a quality or metallurgical assessment.',
    correctiveCategory: 'Decided by the quality or metallurgical assessment.',
    escalation: 'Always escalate for a quality or metallurgical assessment.',
    limitations: `${DEPTH_UNKNOWN} Do not assume that cleaning or a cosmetic repair solves it.`,
    mayBeIntentional: false,
  },
  'Rolled pit': {
    description: 'A pit in the rolled surface.',
    examine: 'Depth and extent, with calibrated measurement.',
    nextStep:
      'Measure depth and extent with calibrated equipment and compare them with the applicable product specifications.',
    correctiveCategory: 'Decided by engineering after the measurement.',
    escalation: 'Always request an engineering disposition.',
    limitations: DEPTH_UNKNOWN,
    mayBeIntentional: false,
  },
  Crease: {
    description: 'A crease in the surface of the steel.',
    examine: 'Depth, extent and possible associated damage.',
    nextStep:
      'Examine the crease with appropriate inspection methods and compare it with the applicable acceptance criteria.',
    correctiveCategory: 'Rework, only if an approved procedure permits it.',
    escalation: 'Associated damage is possible, or no approved procedure exists.',
    limitations: DEPTH_UNKNOWN,
    mayBeIntentional: false,
  },
}

/** For a class of a future model that nobody has written guidance for yet. */
export const UNKNOWN_CLASS_GUIDANCE: Guidance = {
  description: 'This rule set does not know the class.',
  examine: 'The marked area and its surroundings.',
  nextStep: 'Ask a qualified person to identify the feature before any further step.',
  correctiveCategory: 'None suggested.',
  escalation: 'Always refer the finding to quality engineering.',
  limitations: 'No class-specific guidance exists, so none is shown.',
  mayBeIntentional: false,
}

export function guidanceFor(classLabel: string): Guidance {
  return Object.hasOwn(GUIDANCE, classLabel)
    ? (GUIDANCE[classLabel] ?? UNKNOWN_CLASS_GUIDANCE)
    : UNKNOWN_CLASS_GUIDANCE
}

export const intentionalFeatureText = ({ mayBeIntentional }: Guidance) =>
  mayBeIntentional
    ? 'Possibly. Check the drawing and specification before calling it a defect.'
    : 'Not indicated by this rule set. The product specification decides.'

/** The same careful start for every result with findings. Never "accept" or "reject". */
export const INITIAL_DISPOSITION = 'Hold for qualified human review'

/** Possible paths for the responsible person, not a recommendation of one of them. */
export const DISPOSITION_PATHS = [
  'Accept as-is, after verification against the specification',
  'Rework under an approved procedure',
  'Further inspection',
  'Reject or scrap, after authorized confirmation that the acceptance criteria are not met',
] as const

export const GUIDANCE_WARNING =
  'Preliminary inspection guidance, not a validated repair procedure. It does not decide whether a part is acceptable or safe. The responsible qualified reviewer makes the decision and may disagree.'

export const LIMITATIONS = [
  'A detected class does not establish a nonconformance. Only the applicable specification does.',
  'The model can miss defects and report false ones. No findings does not prove that the material is free of defects.',
  'Model scores only sort findings. They are not probabilities.',
  'The model does not assess depth, severity, material integrity or product safety.',
  'All positions and sizes are in pixels. Without a verified calibration they cannot be converted into physical dimensions.',
  'The model was trained on line-scan images of steel strips. Its quality on camera photos has not been measured.',
  'Reviews from the time before accounts existed have a typed name that nobody verified. They are marked.',
] as const

/** Every class once, in the order of the findings. */
export const distinctClasses = (detections: readonly { class_label: string }[]) => [
  ...new Set(detections.map((item) => item.class_label)),
]
