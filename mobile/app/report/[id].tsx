import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { Image, Text, View } from 'react-native';
import { Badge, Banner, Button, Card, Chips, Field, H2, Loading, P, Row, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { confidenceBand, dateTime, DISEASES, pct, REASON_TEXT, STATUS_TEXT } from '../../src/lib/format';
import { colors, diseaseColor } from '../../src/lib/theme';
import type { AgronomistCard, Report } from '../../src/lib/types';

export default function ReportScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const reportId = Number(id);
  const { api, user } = useAuth();
  const { data: r, error, loading, refreshing, reload } = useLoad(() => api.report(reportId));
  const [local, setLocal] = useState<Report | null>(null);
  const report = local ?? r;

  useEffect(() => { if (r) setLocal(null); }, [r]);

  // While an agronomist is working on it, check for their answer every 15 seconds (no push notifications yet).
  useEffect(() => {
    if (!report || !['awaiting_agronomist', 'in_review'].includes(report.status)) return;
    const t = setInterval(reload, 15000);
    return () => clearInterval(t);
  }, [report?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  if (loading) return <Loading />;
  if (error || !report) return <Screen><Banner>{error ?? 'Report not found.'}</Banner></Screen>;

  const key = report.final.disease_key;
  const band = confidenceBand(report.ai.confidence);
  const t = report.treatment;
  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      <Image source={api.imageSource(report.id)} style={{ width: '100%', height: 240, borderRadius: 14, backgroundColor: '#e3e9e2', marginBottom: 12 }} resizeMode="cover" />

      <Card>
        <P muted>{report.final.source === 'agronomist' ? 'Agronomist diagnosis' : 'Detected by the AI model'}</P>
        <Text style={{ fontSize: 26, fontWeight: '800', color: diseaseColor[key] ?? colors.text }}>{report.final.disease_name}</Text>
        <P muted>{dateTime(report.created_at)}{report.plot ? ` · ${report.plot.name}` : ''}</P>
        <View style={{ height: 8 }} />
        <Row>
          <Badge text={`AI: ${report.ai.disease_name} ${pct(report.ai.confidence)}`} color={band === 'low' ? colors.warn : colors.primary} />
          {report.status !== 'ai_result' ? <Badge text={STATUS_TEXT[report.status]} color={colors.info} /> : null}
        </Row>
        {band === 'low' ? <P muted style={{ marginTop: 8 }}>The model is not very sure about this leaf, so treat the result with care.</P> : null}
        {report.ai.probs ? (
          <View style={{ marginTop: 12, gap: 6 }}>
            {Object.entries(report.ai.probs).sort((a, b) => b[1] - a[1]).map(([k, p]) => (
              <View key={k}>
                <Text style={{ fontSize: 12, color: colors.muted }}>{DISEASES.find(([d]) => d === k)?.[1] ?? k}: {pct(p)}</Text>
                <View style={{ height: 6, borderRadius: 3, backgroundColor: '#e3e9e2' }}>
                  <View style={{ height: 6, borderRadius: 3, width: `${Math.max(2, Math.round(p * 100))}%`, backgroundColor: diseaseColor[k] ?? colors.primary }} />
                </View>
              </View>
            ))}
          </View>
        ) : null}
        <P muted style={{ fontSize: 11, marginTop: 8 }}>Model: {report.ai.model_version}</P>
      </Card>

      {report.review?.status === 'answered' ? (
        <Card style={{ borderColor: colors.ok }}>
          <H2>Agronomist's answer</H2>
          <P>{report.review.advice}</P>
          <P muted style={{ marginTop: 6 }}>
            {report.review.agronomist?.name}{report.review.agronomist?.qualification ? `, ${report.review.agronomist.qualification}` : ''}
          </P>
        </Card>
      ) : null}

      {t ? (
        <Card>
          <H2>About {t.name}</H2>
          <P>{t.symptoms}</P>
          {t.treatment.length ? <><H2>What to do</H2>{t.treatment.map((x, i) => <P key={i}>• {x}</P>)}</> : null}
          {t.prevention.length ? <><H2>Prevention</H2>{t.prevention.map((x, i) => <P key={i}>• {x}</P>)}</> : null}
          {!t.reviewed ? <Banner kind="warn">This guidance is general advice that has not yet been reviewed by an agronomist. Check product labels and local rules before using any chemical.</Banner> : null}
        </Card>
      ) : null}

      {user?.role === 'farmer' ? <FarmerConsult report={report} onChanged={setLocal} /> : <AgronomistActions report={report} onChanged={setLocal} />}

      {report.events?.length ? (
        <Card>
          <H2>Timeline</H2>
          {report.events.map((e, i) => (
            <View key={i} style={{ marginBottom: 8 }}>
              <Text style={{ fontSize: 12, color: colors.muted }}>{dateTime(e.ts)}</Text>
              <P>{e.text}</P>
            </View>
          ))}
        </Card>
      ) : null}
    </Screen>
  );
}

function FarmerConsult({ report, onChanged }: { report: Report; onChanged: (r: Report) => void }) {
  const { api } = useAuth();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState('');
  const [chosen, setChosen] = useState('');
  const [disagree, setDisagree] = useState(false);
  const [list, setList] = useState<AgronomistCard[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const hasOpen = report.review && report.review.status !== 'answered';

  useEffect(() => { if (open) api.agronomists().then(setList).catch(() => undefined); }, [open, api]);

  if (hasOpen) {
    const a = report.review!.agronomist;
    return (
      <Banner kind="info">
        {REASON_TEXT[report.review!.reason]}. {a ? `Sent to ${a.name} (${a.district}).` : 'No agronomist is free right now; it is waiting in the shared queue.'}
        {report.review!.status === 'in_review' ? ' They are reviewing it now.' : ''} This page refreshes by itself.
      </Banner>
    );
  }
  if (!open) {
    return (
      <>
        <Button title={report.review?.status === 'answered' ? 'Ask again' : 'Ask an agronomist'} kind="secondary" onPress={() => setOpen(true)} />
        <View style={{ height: 8 }} />
      </>
    );
  }
  async function send() {
    setBusy(true);
    setProblem(null);
    try {
      onChanged(await api.consult(report.id, { note: note.trim() || undefined, agronomist_id: chosen ? Number(chosen) : null, disagree }));
      setOpen(false);
    } catch (e) {
      setProblem(e instanceof Error ? e.message : 'Could not send.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card>
      <H2>Ask an agronomist</H2>
      {problem ? <Banner>{problem}</Banner> : null}
      <Chips label="Do you disagree with the result?" value={disagree ? 'yes' : ''} options={[['yes', 'I do not agree with it']]} onChange={(v) => setDisagree(v === 'yes')} />
      <Field label="What should they know?" value={note} onChangeText={setNote} multiline autoCapitalize="sentences" placeholder="e.g. spots appeared after the rain" />
      <Chips label="Who? (leave empty for the nearest)" value={chosen}
        options={list.map((a) => [String(a.id), `${a.name}${a.distance_km != null ? ` · ${a.distance_km} km` : ''}`])} onChange={setChosen} />
      <Button title="Send to agronomist" onPress={send} loading={busy} />
      <Button title="Cancel" kind="secondary" onPress={() => setOpen(false)} />
    </Card>
  );
}

function AgronomistActions({ report, onChanged }: { report: Report; onChanged: (r: Report) => void }) {
  const { api } = useAuth();
  const router = useRouter();
  const [diagnosis, setDiagnosis] = useState<string>(report.ai.disease_key);
  const [advice, setAdvice] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const rv = report.review;
  if (!rv) return null;
  if (rv.status === 'answered') return <Banner kind="ok">You answered this consultation.</Banner>;

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setProblem(null);
    try { const r = await fn(); if (r && typeof r === 'object' && 'id' in r) onChanged(r as Report); }
    catch (e) { setProblem(e instanceof Error ? e.message : 'Failed.'); }
    finally { setBusy(false); }
  }

  return (
    <Card>
      <H2>Consultation</H2>
      <P muted>{REASON_TEXT[rv.reason]}{report.farmer ? ` · ${report.farmer.name}, ${report.farmer.district ?? ''}` : ''}</P>
      {rv.farmer_note ? <P>Farmer's note: {rv.farmer_note}</P> : null}
      {problem ? <Banner>{problem}</Banner> : null}
      {rv.status === 'awaiting' ? (
        <>
          <Button title="Accept this case" onPress={() => run(() => api.accept(report.id))} loading={busy} />
          <Button title="Decline" kind="secondary" onPress={() => run(async () => { await api.decline(report.id); router.back(); })} />
        </>
      ) : (
        <>
          <Chips label="Your diagnosis" value={diagnosis} options={DISEASES as [string, string][]} onChange={(v) => v && setDiagnosis(v)} />
          <Field label="Advice for the farmer" value={advice} onChangeText={setAdvice} multiline autoCapitalize="sentences" hint="At least 10 characters." />
          <Button title="Send answer" onPress={() => run(() => api.reply(report.id, diagnosis, advice))} loading={busy} />
        </>
      )}
    </Card>
  );
}
