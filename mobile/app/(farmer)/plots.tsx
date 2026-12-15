import { useRouter } from 'expo-router';
import React from 'react';
import { Text } from 'react-native';
import { Badge, Banner, Button, Card, Empty, Loading, P, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { dateTime, stageLabel } from '../../src/lib/format';
import { colors } from '../../src/lib/theme';

export default function Plots() {
  const { api } = useAuth();
  const router = useRouter();
  const { data, error, loading, refreshing, reload } = useLoad(() => api.plots());

  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      <Button title="Add a plot" onPress={() => router.push('/plot/new')} />
      {error ? <Banner>{error}</Banner> : null}
      {loading ? <Loading /> : data && data.length === 0 ? (
        <Empty title="No plots yet" hint="Add your rice fields so every scan can be linked to the right field." />
      ) : data?.map((p) => (
        <Card key={p.id} onPress={() => router.push(`/plot/${p.id}`)}>
          <Text style={{ fontSize: 17, fontWeight: '700', color: colors.text }}>{p.name}</Text>
          <P muted>{p.area_hectares} ha{p.rice_variety ? ` · ${p.rice_variety}` : ''}</P>
          {p.growth_stage ? <P muted>Stage: {stageLabel(p.growth_stage)}</P> : null}
          <P muted style={{ fontSize: 12 }}>
            {p.report_count ? `${p.report_count} scan${p.report_count === 1 ? '' : 's'}, last ${dateTime(p.last_report_at)}` : 'No scans yet'}
          </P>
          {p.status !== 'active' ? <Badge text={p.status} color={colors.muted} /> : null}
        </Card>
      ))}
    </Screen>
  );
}
