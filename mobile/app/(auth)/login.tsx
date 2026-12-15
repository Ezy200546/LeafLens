import { Link, useRouter } from 'expo-router';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Banner, Button, Field, H1, P, Screen } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { colors } from '../../src/lib/theme';
import { hasErrors, validateLogin, Errors } from '../../src/lib/validators';

export default function Login() {
  const { signIn, api } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Errors>({});
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    const e = validateLogin({ email, password });
    setErrors(e);
    setProblem(null);
    if (hasErrors(e)) return;
    setBusy(true);
    try {
      await signIn(email, password);
      router.replace('/');
    } catch (err) {
      setProblem(err instanceof Error ? err.message : 'Could not log in.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <View style={{ marginTop: 56, marginBottom: 24 }}>
        <Text style={{ fontSize: 34, fontWeight: '900', color: colors.primaryDark }}>LeafLens</Text>
        <P muted>Rice leaf disease detection with agronomist support.</P>
      </View>
      <H1>Log in</H1>
      {problem ? <Banner>{problem}</Banner> : null}
      <Field label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" autoComplete="email" error={errors.email} />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry error={errors.password} />
      <Button title="Log in" onPress={submit} loading={busy} />
      <View style={{ height: 12 }} />
      <Link href="/register" style={{ color: colors.primary, fontSize: 16, textAlign: 'center', fontWeight: '600' }}>
        New here? Create an account
      </Link>
      <P muted style={{ marginTop: 24, fontSize: 12 }}>Server: {api.baseUrl}</P>
    </Screen>
  );
}
