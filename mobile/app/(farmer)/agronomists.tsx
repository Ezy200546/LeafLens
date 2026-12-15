import React from 'react';
import { Text } from 'react-native';
import { Badge, Banner, Card, Empty, Loading, P, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { colors } from '../../src/lib/theme';

/** Directory of ADMIN-VERIFIED agronomists, nearest first. To consult one, open a diagnosis and tap "Ask an agronomist". */
export default function Agronomists() {
  const { api } = useAuth();
  const { data, error, loading, refreshing, reload } = useLoad(() => api.agronomists());
  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      <Banner kind="info">These agronomists were approved by an administrator. To ask one about a leaf, open a diagnosis from History and tap "Ask an agronomist".</Banner>
      {error ? <Banner>{error}</Banner> : null}
      {loading ? <Loading /> : data && data.length === 0 ? <Empty title="No verified agronomists yet" /> : data?.map((a) => (
        <Card key={a.id}>
          <Text style={{ fontSize: 17, fontWeight: '700', color: colors.text }}>{a.name}</Text>
          <P muted>{a.qualification}, {a.institution}</P>
          <P muted>{a.district}{a.distance_km != null ? ` · about ${a.distance_km} km away` : ''} · {a.experience_years} yr experience</P>
          <P style={{ marginTop: 6 }}>{a.bio}</P>
          {a.is_demo ? <Badge text="Demo account, not a real verified person" color={colors.warn} /> : null}
        </Card>
      ))}
    </Screen>
  );
}
