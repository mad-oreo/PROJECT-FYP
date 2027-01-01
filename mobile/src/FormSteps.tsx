import { useEntrance } from "@/motion";
import { Animated, Text, View } from "react-native";
import { useTheme } from "@/theme";

export function FormSteps({ page, names }: { page: number; names: string[] }) {
  const { palette, type } = useTheme();
  const progress = useEntrance(330, page);
  return (
    <View style={{ gap: 8 }}>
      <Text accessibilityLiveRegion="polite" style={type.label}>{`${page + 1} of ${names.length}  ·  ${names[page]}`}</Text>
      <View style={{ flexDirection: "row", gap: 6 }}>
        {names.map((name, i) => (
          <View key={name} style={{ flex: 1, height: 5, borderRadius: 4, backgroundColor: palette.track, overflow: "hidden" }}>
            {i <= page && (
              <Animated.View style={{
                flex: 1, backgroundColor: palette.strong, transformOrigin: "left center",
                transform: [{ scaleX: i === page ? progress : 1 }],
              }} />
            )}
          </View>
        ))}
      </View>
    </View>
  );
}
