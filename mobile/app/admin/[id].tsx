import { useLocalSearchParams } from 'expo-router';
import React, { useState } from 'react';
import { Linking } from 'react-native';
import { Badge, Banner, Button, Card, Field, H2, Loading, P, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { dateTime } from '../../src/lib/format';
import { colors } from '../../src/lib/theme';
import type { Application } from '../../src/lib/types';

export default function ApplicationDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const aid = Number(id);
  const { api } = useAuth();
  const { data, error, loading, reload } = useLoad(() => api.application(aid));
  const [app, setApp] = useState<Application | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const a = app ?? data;

  async function run(fn: () => Promise<Application>) {
    setBusy(true);
    setProblem(null);
    try { setApp(await fn()); setReason(''); }
    catch (e) { setProblem(e instanceof Error ? e.message : 'Failed.'); }
    finally { setBusy(false); }
  }

  async function openDocument() {
    setProblem(null);
    try {
      // A link that stops working after 10 minutes and can only be created by an administrator.
      await Linking.openURL(await api.documentLink(aid));
    } catch (e) { setProblem(e instanceof Error ? e.message : 'Could not open the document.'); }
  }

  if (loading) return <Loading />;
  if (error || !a) return <Screen><Banner>{error ?? 'Not found.'}</Banner></Screen>;
  return (
    <Screen onRefresh={reload}>
      {problem ? <Banner>{problem}</Banner> : null}
      <Card>
        <H2>{a.name}</H2>
        <Badge text={a.status} color={a.status === 'approved' ? colors.ok : a.status === 'pending' ? colors.warn : colors.danger} />
        <P muted style={{ marginTop: 8 }}>{a.email} · {a.phone}</P>
        <P muted>{a.district}</P>
        <P style={{ marginTop: 8 }}>Qualification: {a.qualification}</P>
        <P>Institution: {a.institution}</P>
        <P>Experience: {a.experience_years} years</P>
        <P style={{ marginTop: 8 }}>{a.bio}</P>
        <P muted style={{ marginTop: 8, fontSize: 12 }}>Sent {dateTime(a.submitted_at)}</P>
        {a.rejection_reason ? <Banner kind="warn">Rejected: {a.rejection_reason}</Banner> : null}
        {a.suspension_reason ? <Banner kind="warn">Suspended: {a.suspension_reason}</Banner> : null}
      </Card>
      <Banner kind="info">Verification is a manual review: open the uploaded document and decide whether it supports the stated qualification. The app does not check identity automatically.</Banner>
      {a.has_document ? <Button title={`Open document (${a.document_name ?? 'file'})`} kind="secondary" onPress={openDocument} /> : null}

      {a.status === 'pending' || a.status === 'rejected' ? <Button title="Approve" onPress={() => run(() => api.approve(aid))} loading={busy} /> : null}
      {a.status === 'pending' || a.status === 'approved' ? (
        <Card>
          <Field label={a.status === 'pending' ? 'Reason (required to reject)' : 'Reason (required to suspend)'} value={reason} onChangeText={setReason} multiline autoCapitalize="sentences" />
          {a.status === 'pending' ? <Button title="Reject" kind="danger" onPress={() => run(() => api.reject(aid, reason))} loading={busy} /> : null}
          {a.status === 'approved' ? <Button title="Suspend" kind="danger" onPress={() => run(() => api.suspend(aid, reason))} loading={busy} /> : null}
        </Card>
      ) : null}
      {a.status === 'suspended' ? <Button title="Reactivate" onPress={() => run(() => api.reactivate(aid))} loading={busy} /> : null}
    </Screen>
  );
}
