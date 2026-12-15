import * as DocumentPicker from 'expo-document-picker';
import { Link, useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Banner, Button, Card, Chips, Field, H1, H2, P, Picker, Screen } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { colors } from '../../src/lib/theme';
import type { PickedFile } from '../../src/lib/types';
import { Errors, hasErrors, validateAccount, validateAgronomist } from '../../src/lib/validators';

export default function Register() {
  const { api, signInWith } = useAuth();
  const router = useRouter();
  const [role, setRole] = useState<'farmer' | 'agronomist'>('farmer');
  const [districts, setDistricts] = useState<string[]>([]);
  const [v, setV] = useState({ name: '', email: '', password: '', confirm: '', phone: '', district: '', village: '',
    qualification: '', institution: '', experience_years: '', bio: '' });
  const [doc, setDoc] = useState<PickedFile | null>(null);
  const [errors, setErrors] = useState<Errors>({});
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState<string | null>(null);
  const set = (k: keyof typeof v) => (t: string) => setV((o) => ({ ...o, [k]: t }));

  useEffect(() => { api.districts().then(setDistricts).catch((e) => setProblem(e.message)); }, [api]);

  async function pickDocument() {
    const r = await DocumentPicker.getDocumentAsync({ type: ['application/pdf', 'image/*'], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setDoc({ uri: a.uri, name: a.name, type: a.mimeType ?? 'application/octet-stream' });
  }

  async function submit() {
    setProblem(null);
    const e = validateAccount(v);
    if (role === 'agronomist') Object.assign(e, validateAgronomist({ ...v, hasDocument: !!doc }));
    setErrors(e);
    if (hasErrors(e)) return;
    setBusy(true);
    try {
      const base = { name: v.name.trim(), email: v.email.trim(), password: v.password, phone: v.phone.replace(/[\s-]/g, ''), district: v.district };
      if (role === 'farmer') {
        const r = await api.registerFarmer({ ...base, village: v.village.trim() || undefined });
        await signInWith(r.token, r.user);
        router.replace('/');
      } else {
        const r = await api.registerAgronomist({
          ...base, qualification: v.qualification.trim(), institution: v.institution.trim(),
          experience_years: v.experience_years.trim(), bio: v.bio.trim(), document: doc!,
        });
        setSubmitted(r.message); // no session: an administrator must approve first
      }
    } catch (err) {
      setProblem(err instanceof Error ? err.message : 'Could not register.');
    } finally {
      setBusy(false);
    }
  }

  if (submitted) {
    return (
      <Screen>
        <View style={{ marginTop: 48 }}>
          <H1>Application sent</H1>
          <Banner kind="ok">{submitted}</Banner>
          <P muted>Farmers can only consult agronomists whose qualification documents an administrator has reviewed.</P>
          <View style={{ height: 16 }} />
          <Button title="Back to log in" onPress={() => router.replace('/login')} />
        </View>
      </Screen>
    );
  }

  return (
    <Screen>
      <H1>Create account</H1>
      <Chips label="I am a…" value={role} options={[['farmer', 'Farmer'], ['agronomist', 'Agronomist']]}
        onChange={(r) => r && setRole(r as 'farmer' | 'agronomist')} />
      {role === 'agronomist' ? <Banner kind="info">Agronomist accounts are checked by an administrator before you can log in.</Banner> : null}
      {problem ? <Banner>{problem}</Banner> : null}

      <Field label="Full name" value={v.name} onChangeText={set('name')} autoCapitalize="words" error={errors.name} />
      <Field label="Email" value={v.email} onChangeText={set('email')} keyboardType="email-address" error={errors.email} />
      <Field label="Phone" value={v.phone} onChangeText={set('phone')} keyboardType="phone-pad" error={errors.phone}
        hint="Not verified in this prototype." />
      <Picker label="District" value={v.district} options={districts} onChange={set('district')} error={errors.district} />
      <Field label="Password" value={v.password} onChangeText={set('password')} secureTextEntry error={errors.password} hint="At least 8 characters." />
      <Field label="Confirm password" value={v.confirm} onChangeText={set('confirm')} secureTextEntry error={errors.confirm} />

      {role === 'farmer' ? (
        <Field label="Village (optional)" value={v.village} onChangeText={set('village')} autoCapitalize="words" />
      ) : (
        <Card>
          <H2>Professional details</H2>
          <Field label="Agricultural qualification" value={v.qualification} onChangeText={set('qualification')} autoCapitalize="sentences" error={errors.qualification} placeholder="e.g. BSc in Agriculture" />
          <Field label="Institution / university" value={v.institution} onChangeText={set('institution')} autoCapitalize="words" error={errors.institution} />
          <Field label="Years of experience" value={v.experience_years} onChangeText={set('experience_years')} keyboardType="number-pad" error={errors.experience_years} />
          <Field label="Professional description" value={v.bio} onChangeText={set('bio')} multiline autoCapitalize="sentences" error={errors.bio} />
          <Button title={doc ? `Document: ${doc.name}` : 'Attach qualification document'} kind="secondary" onPress={pickDocument} />
          {errors.document ? <P style={{ color: colors.danger, fontSize: 13 }}>{errors.document}</P> : <P muted style={{ fontSize: 12 }}>PDF, PNG or JPEG, up to 5 MB.</P>}
        </Card>
      )}

      <Button title={role === 'farmer' ? 'Create account' : 'Submit application'} onPress={submit} loading={busy} />
      <View style={{ height: 12 }} />
      <Link href="/login" style={{ color: colors.primary, fontSize: 16, textAlign: 'center', fontWeight: '600' }}>
        I already have an account
      </Link>
    </Screen>
  );
}
