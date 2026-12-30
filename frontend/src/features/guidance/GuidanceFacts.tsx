import { Fact, FactList } from '../inspections/FactList'
import { type Guidance, intentionalFeatureText } from './guidance'

export function GuidanceFacts({ guidance }: { guidance: Guidance }) {
  return (
    <FactList>
      <Fact name="Description">{guidance.description}</Fact>
      <Fact name="Intentional feature?">{intentionalFeatureText(guidance)}</Fact>
      <Fact name="Examine">{guidance.examine}</Fact>
      <Fact name="Next step">{guidance.nextStep}</Fact>
      <Fact name="Possible correction">{guidance.correctiveCategory}</Fact>
      <Fact name="Escalate if">{guidance.escalation}</Fact>
      <Fact name="Limitations">{guidance.limitations}</Fact>
    </FactList>
  )
}
