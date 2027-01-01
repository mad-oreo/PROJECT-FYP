import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { ApiError, createRunner, listRunners } from "@/api";
import { useSession } from "@/session";
import { useLoad } from "@/useLoad";
import { fonts, makeStyles, radius } from "@/theme";
import { Card, ErrorNotice, Field, Notice, PrimaryButton } from "@/ui";

export function ProfileList() {
  const styles = useStyles();
  const { slug, setSlug, bump } = useSession();
  const runners = useLoad(() => listRunners(), false);

  const pick = (s: string) => {
    setSlug(s);
    bump();
  };

  return (
    <Card title="Runner profiles">
      {runners.error ? <ErrorNotice error={runners.error} onRetry={runners.reload} /> : null}
      {runners.data && runners.data.length === 0 ? <Notice kind="info">No profiles yet. Create one to get started.</Notice> : null}
      {runners.data?.map((r) => {
        const on = r.slug === slug;
        return (
          <Pressable
            key={r.slug}
            onPress={() => pick(r.slug)}
            accessibilityRole="button"
            accessibilityState={{ selected: on }}
            style={[styles.runner, on && styles.runnerOn]}
          >
            <View style={[styles.radio, on && styles.radioOn]}>{on ? <View style={styles.radioDot} /> : null}</View>
            <Text style={styles.runnerName}>{on ? `${r.name} (selected)` : r.name}</Text>
          </Pressable>
        );
      })}
      <PrimaryButton title="Reload list" secondary onPress={runners.reload} busy={runners.loading} />
    </Card>
  );
}

export function CreateProfile() {
  const { setSlug, bump } = useSession();
  const [newName, setNewName] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);

  const create = async () => {
    setCreateError(null);
    try {
      const r = await createRunner(newName.trim());
      setNewName("");
      setSlug(r.slug);
      bump();
    } catch (e) {
      setCreateError(e instanceof ApiError ? e.message : String(e));
    }
  };

  return (
    <Card title="Create your profile">
      <Field label="Name" value={newName} onChangeText={setNewName} autoCapitalize="words" placeholder="For example Aina" />
      {createError ? <Notice kind="error">{createError}</Notice> : null}
      <PrimaryButton title="Create profile" onPress={create} disabled={newName.trim().length === 0} />
    </Card>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  runner: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 52, paddingHorizontal: 14, borderRadius: radius.control, backgroundColor: palette.control, borderWidth: 1.5, borderColor: "transparent" },
  runnerOn: { backgroundColor: palette.tintSoft, borderColor: palette.tintBorder },
  radio: { width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: palette.faint, alignItems: "center", justifyContent: "center" },
  radioOn: { borderColor: palette.red },
  radioDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: palette.red },
  runnerName: { flex: 1, fontFamily: fonts.heading, fontSize: 15, color: palette.ink },
}));
