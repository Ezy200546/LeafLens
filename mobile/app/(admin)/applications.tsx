import { useRouter } from 'expo-router';
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { Badge, Banner, Card, Chips, Empty, Loading, P, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { dateTime } from '../../src/lib/format';
import { colors } from '../../src/lib/theme';

const TONE: Record<string, string> = { pending: colors.warn, approved: colors.ok, rejected: colors.danger, suspended: colors.danger };

export default function Applications() {
  const { api } = useAuth();
  const router = useRouter();
  const [status, setStatus] = useState('pending');
  const { data, error, loading, refreshing, reload } = useLoad(() => api.applications(status || undefined));
  // useLoad runs once per focus, so reload when the filter changes (not on first render)
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } reload(); }, [status]); // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (v: string) => v && setStatus(v);

  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      <Chips label="Show" value={status} onChange={pick}
        options={[['pending', 'Pending'], ['approved', 'Approved'], ['rejected', 'Rejected'], ['suspended', 'Suspended']]} />
      {error ? <Banner>{error}</Banner> : null}
      {loading ? <Loading /> : data && data.length === 0 ? <Empty title="Nothing here" /> : data?.map((a) => (
        <Card key={a.id} onPress={() => router.push({ pathname: '/admin/[id]', params: { id: String(a.id) } })}>
          <Text style={{ fontSize: 16, fontWeight: '700', color: colors.text }}>{a.name}</Text>
          <P muted>{a.qualification}, {a.institution}</P>
          <P muted style={{ fontSize: 12 }}>{a.district} · sent {dateTime(a.submitted_at)}</P>
          <Badge text={a.status} color={TONE[a.status]} />
        </Card>
      ))}
    </Screen>
  );
}
