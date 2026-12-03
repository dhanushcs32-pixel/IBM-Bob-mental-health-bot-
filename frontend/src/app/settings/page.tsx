import ConsentSettings from "@/components/consent/ConsentSettings";

export default function SettingsPage(): React.JSX.Element {
  return (
    <section aria-label="Privacy and consent settings">
      <h1 className="text-xl font-semibold text-text mb-5">Settings & Privacy</h1>
      <ConsentSettings />
    </section>
  );
}
