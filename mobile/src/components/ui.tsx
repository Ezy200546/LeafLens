import { useFocusEffect } from 'expo-router';
import React, { useCallback, useRef, useState } from 'react';
import {
  ActivityIndicator, FlatList, KeyboardAvoidingView, Modal, Platform, Pressable, RefreshControl, ScrollView,
  StyleSheet, Text, TextInput, View, ViewStyle,
} from 'react-native';
import { colors, space } from '../lib/theme';

// ------------------------------------------------------------------ layout
export function Screen({ children, onRefresh, refreshing, padded = true }: {
  children: React.ReactNode; onRefresh?: () => void; refreshing?: boolean; padded?: boolean;
}) {
  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.bg }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView
        contentContainerStyle={[padded && { padding: space.lg }, { paddingBottom: 40 }]}
        keyboardShouldPersistTaps="handled"
        refreshControl={onRefresh ? <RefreshControl refreshing={!!refreshing} onRefresh={onRefresh} /> : undefined}
      >
        {children}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

export function Card({ children, style, onPress }: { children: React.ReactNode; style?: ViewStyle; onPress?: () => void }) {
  const body = <View style={[s.card, style]}>{children}</View>;
  return onPress ? <Pressable onPress={onPress} style={({ pressed }) => ({ opacity: pressed ? 0.7 : 1 })}>{body}</Pressable> : body;
}

export const H1 = ({ children }: { children: React.ReactNode }) => <Text style={s.h1}>{children}</Text>;
export const H2 = ({ children }: { children: React.ReactNode }) => <Text style={s.h2}>{children}</Text>;
export const P = ({ children, muted, style }: { children: React.ReactNode; muted?: boolean; style?: object }) => (
  <Text style={[s.p, muted && { color: colors.muted }, style]}>{children}</Text>
);
export const Row = ({ children, style }: { children: React.ReactNode; style?: ViewStyle }) => (
  <View style={[{ flexDirection: 'row', alignItems: 'center', gap: space.sm }, style]}>{children}</View>
);

// ------------------------------------------------------------------ controls
export function Button({ title, onPress, kind = 'primary', loading, disabled }: {
  title: string; onPress: () => void; kind?: 'primary' | 'secondary' | 'danger'; loading?: boolean; disabled?: boolean;
}) {
  const bg = kind === 'primary' ? colors.primary : kind === 'danger' ? colors.danger : colors.card;
  const fg = kind === 'secondary' ? colors.primary : '#fff';
  const off = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      onPress={off ? undefined : onPress}
      style={({ pressed }) => [s.btn, { backgroundColor: bg, opacity: off ? 0.5 : pressed ? 0.8 : 1 },
        kind === 'secondary' && { borderWidth: 1, borderColor: colors.primary }]}
    >
      {loading ? <ActivityIndicator color={fg} /> : <Text style={[s.btnText, { color: fg }]}>{title}</Text>}
    </Pressable>
  );
}

export function Field({ label, error, hint, ...props }: {
  label: string; error?: string; hint?: string;
} & React.ComponentProps<typeof TextInput>) {
  return (
    <View style={{ marginBottom: space.md }}>
      <Text style={s.label}>{label}</Text>
      <TextInput
        placeholderTextColor="#9aa89b"
        autoCapitalize="none"
        {...props}
        style={[s.input, props.multiline && { minHeight: 90, textAlignVertical: 'top' }, !!error && { borderColor: colors.danger }]}
      />
      {error ? <Text style={s.err}>{error}</Text> : hint ? <Text style={s.hint}>{hint}</Text> : null}
    </View>
  );
}

/** Pick one value from a long list (districts) in a searchable pop-up. */
export function Picker({ label, value, options, onChange, error, placeholder = 'Choose…' }: {
  label: string; value: string; options: string[]; onChange: (v: string) => void; error?: string; placeholder?: string;
}) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const shown = options.filter((o) => o.toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <View style={{ marginBottom: space.md }}>
      <Text style={s.label}>{label}</Text>
      <Pressable onPress={() => setOpen(true)} style={[s.input, { justifyContent: 'center' }, !!error && { borderColor: colors.danger }]}>
        <Text style={{ color: value ? colors.text : '#9aa89b', fontSize: 16 }}>{value || placeholder}</Text>
      </Pressable>
      {error ? <Text style={s.err}>{error}</Text> : null}
      <Modal visible={open} animationType="slide" onRequestClose={() => setOpen(false)}>
        <View style={{ flex: 1, backgroundColor: colors.bg, paddingTop: 56 }}>
          <View style={{ padding: space.lg }}>
            <H2>{label}</H2>
            <TextInput value={q} onChangeText={setQ} placeholder="Search" style={s.input} autoCapitalize="none" />
          </View>
          <FlatList
            data={shown}
            keyExtractor={(i) => i}
            keyboardShouldPersistTaps="handled"
            renderItem={({ item }) => (
              <Pressable onPress={() => { onChange(item); setOpen(false); setQ(''); }} style={s.option}>
                <Text style={{ fontSize: 16, color: colors.text, fontWeight: item === value ? '700' : '400' }}>{item}</Text>
              </Pressable>
            )}
            ListEmptyComponent={<P muted style={{ padding: space.lg }}>Nothing matches.</P>}
          />
          <View style={{ padding: space.lg }}><Button title="Close" kind="secondary" onPress={() => setOpen(false)} /></View>
        </View>
      </Modal>
    </View>
  );
}

/** Pick one of a few values shown as chips. */
export function Chips({ label, value, options, onChange }: {
  label: string; value: string; options: [string, string][]; onChange: (v: string) => void;
}) {
  return (
    <View style={{ marginBottom: space.md }}>
      <Text style={s.label}>{label}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.sm }}>
        {options.map(([k, text]) => (
          <Pressable key={k} onPress={() => onChange(value === k ? '' : k)}
            style={[s.chip, value === k && { backgroundColor: colors.primary, borderColor: colors.primary }]}>
            <Text style={{ color: value === k ? '#fff' : colors.text, fontSize: 14 }}>{text}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}

// ------------------------------------------------------------------ feedback
export function Banner({ kind = 'error', children }: { kind?: 'error' | 'warn' | 'info' | 'ok'; children: React.ReactNode }) {
  const map = {
    error: [colors.dangerSoft, colors.danger], warn: [colors.warnSoft, colors.warn],
    info: [colors.infoSoft, colors.info], ok: [colors.primarySoft, colors.primaryDark],
  } as const;
  const [bg, fg] = map[kind];
  return (
    <View style={{ backgroundColor: bg, borderRadius: 10, padding: space.md, marginBottom: space.md }}>
      <Text style={{ color: fg, fontSize: 14, lineHeight: 20 }}>{children}</Text>
    </View>
  );
}

export function Badge({ text, color = colors.primary }: { text: string; color?: string }) {
  return (
    <View style={{ backgroundColor: color + '22', paddingHorizontal: 10, paddingVertical: 3, borderRadius: 12, alignSelf: 'flex-start' }}>
      <Text style={{ color, fontSize: 12, fontWeight: '700' }}>{text}</Text>
    </View>
  );
}

export const Loading = () => <View style={{ padding: 40 }}><ActivityIndicator size="large" color={colors.primary} /></View>;

export const Empty = ({ title, hint }: { title: string; hint?: string }) => (
  <View style={{ alignItems: 'center', padding: 32 }}>
    <Text style={{ fontSize: 16, fontWeight: '600', color: colors.text, textAlign: 'center' }}>{title}</Text>
    {hint ? <Text style={{ color: colors.muted, marginTop: 6, textAlign: 'center' }}>{hint}</Text> : null}
  </View>
);

// ------------------------------------------------------------------ data loading
/** Load data when a screen opens and every time it comes back into view; supports pull-to-refresh. */
export function useLoad<T>(fn: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const fnRef = useRef(fn);
  fnRef.current = fn; // always call the latest loader (e.g. after a filter changed)

  const run = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    try {
      setData(await fnRef.current());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useFocusEffect(useCallback(() => { void run(); }, [run]));
  return { data, error, loading, refreshing, reload: () => run(true) };
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.card, borderRadius: 14, padding: space.lg, marginBottom: space.md, borderWidth: 1, borderColor: colors.border },
  h1: { fontSize: 26, fontWeight: '800', color: colors.text, marginBottom: space.sm },
  h2: { fontSize: 18, fontWeight: '700', color: colors.text, marginBottom: space.sm },
  p: { fontSize: 15, color: colors.text, lineHeight: 22 },
  btn: { paddingVertical: 14, borderRadius: 12, alignItems: 'center', justifyContent: 'center', marginVertical: space.xs },
  btnText: { fontSize: 16, fontWeight: '700' },
  label: { fontSize: 14, fontWeight: '600', color: colors.text, marginBottom: 6 },
  input: { borderWidth: 1, borderColor: colors.border, backgroundColor: '#fff', borderRadius: 10, paddingHorizontal: 12, paddingVertical: 11, fontSize: 16, color: colors.text, minHeight: 46 },
  err: { color: colors.danger, fontSize: 13, marginTop: 4 },
  hint: { color: colors.muted, fontSize: 13, marginTop: 4 },
  chip: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 18, borderWidth: 1, borderColor: colors.border, backgroundColor: '#fff' },
  option: { paddingHorizontal: space.lg, paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: colors.border, backgroundColor: '#fff' },
});
