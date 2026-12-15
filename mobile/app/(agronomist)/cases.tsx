import { useRouter } from 'expo-router';
import React from 'react';
import { Image, Text, View } from 'react-native';
import { Badge, Banner, Card, Empty, H2, Loading, P, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { dateTime, pct, REASON_TEXT } from '../../src/lib/format';
import { colors } from '../../src/lib/theme';
import type { QueueItem } from '../../src/lib/types';

function Item({ q }: { q: QueueItem }) {
  const { api } = useAuth();
  const router = useRouter();
  return (
    <Card onPress={() => router.push({ pathname: '/report/[id]', params: { id: String(q.report_id) } })}>
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <Image source={api.imageSource(q.report_id)} style={{ width: 72, height: 72, borderRadius: 10, backgroundColor: '#e3e9e2' }} />
        <View style={{ flex: 1, gap: 3 }}>
          <Text style={{ fontWeight: '700', fontSize: 16, color: colors.text }}>{q.farmer.name}{q.farmer.district ? `, ${q.farmer.district}` : ''}</Text>
          <P muted>AI said: {q.ai.disease_name} ({pct(q.ai.confidence)})</P>
          <P muted style={{ fontSize: 12 }}>{REASON_TEXT[q.reason]} · {dateTime(q.created_at)}</P>
          {q.status === 'answered' ? <Badge text={`You said: ${q.diagnosis?.name}`} color={colors.ok} /> : <Badge text={q.status === 'in_review' ? 'In review' : 'New'} color={colors.warn} />}
        </View>
      </View>
    </Card>
  );
}

export default function Cases() {
  const { api } = useAuth();
  const { data, error, loading, refreshing, reload } = useLoad(() => api.queue());
  const open = data?.filter((q) => q.status !== 'answered') ?? [];
  const done = data?.filter((q) => q.status === 'answered') ?? [];
  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      {error ? <Banner>{error}</Banner> : null}
      {loading ? <Loading /> : (
        <>
          <H2>Waiting for you</H2>
          {open.length === 0 ? <Empty title="No open cases" hint="Pull down to refresh." /> : open.map((q) => <Item key={q.review_id} q={q} />)}
          <H2>Answered</H2>
          {done.length === 0 ? <Empty title="Nothing answered yet" /> : done.map((q) => <Item key={q.review_id} q={q} />)}
        </>
      )}
    </Screen>
  );
}
