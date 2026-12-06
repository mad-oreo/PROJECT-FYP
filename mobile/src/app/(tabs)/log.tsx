// Log (replaced later by the day / week switch). For now it is the whole-week form.
import { WeekForm } from "@/WeekForm";
import { Screen } from "@/ui";

export default function LogTab() {
  return (
    <Screen eyebrow="Log" title="Log your week">
      <WeekForm />
    </Screen>
  );
}
