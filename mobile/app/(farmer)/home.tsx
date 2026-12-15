import { useRouter } from 'expo-router';
import React from 'react';
import { Text, View } from 'react-native';
import { ReportCard } from '../../src/components/ReportCard';
import { Banner, Button, Card, Empty, H1, H2, Loading, P, Row, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { colors } from '../../src/lib/theme';
import type { FarmerDashboard } from '../../src/lib/types';

function Stat({ n, label, onPress }: { n: number; label: string; onPress?: () => void }) {
  return (
    <Card style={{ flex: 1, alignItems: 'center', paddingVertical: 14 }} onPress={onPress}>
      <Text style={{ fontSize: 26, fontWeight: '800', color: colors.primaryDark }}>{n}</Text>
      <Text style={{ fontSize: 12, color: colors.muted, textAlign: 'center' }}>{label}</Text>
    </Card>
  );
}

export default function Home() {
  const { api, user, signOut } = useAuth();
  const router = useRouter();
  const { data, error, loading, refreshing, reload } = useLoad(() => api.dashboard() as Promise<FarmerDashboard>);

  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      <H1>Hello, {user?.name.split(' ')[0]}</H1>
      <P muted>{user?.district}{user?.village ? `, ${user.village}` : ''}</P>
      <View style={{ height: 12 }} />
      {error ? <Banner>{error}</Banner> : null}
      {loading ? <Loading /> : data ? (
        <>
          {!data.model.available ? (
            <Banner kind="warn">Disease detection is not switched on yet: the trained model is not installed on the server. You can still manage plots and ask agronomists.</Banner>
          ) : null}
          <Button title="Scan a leaf" onPress={() => router.push('/scan')} />
          <View style={{ height: 8 }} />
          <Row style={{ alignItems: 'stretch' }}>
            <Stat n={data.plots} label="Plots" onPress={() => router.push('/plots')} />
            <Stat n={data.reports} label="Scans" onPress={() => router.push('/history')} />
            <Stat n={data.open_consultations} label="Waiting for agronomist" />
            <Stat n={data.answered_consultations} label="Answered" />
          </Row>
          <H2>Recent diagnoses</H2>
          {data.recent.length === 0 ? <Empty title="No scans yet" hint="Scan a leaf to see the result here." /> : data.recent.map((r) => <ReportCard key={r.id} report={r} />)}
        </>
      ) : null}
      <View style={{ height: 16 }} />
      <Button title="Log out" kind="secondary" onPress={signOut} />
    </Screen>
  );
}
