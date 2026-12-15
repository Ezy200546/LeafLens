import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useState } from 'react';
import { Alert } from 'react-native';
import { PlotForm } from '../../src/components/PlotForm';
import { ReportCard } from '../../src/components/ReportCard';
import { Banner, Button, Empty, H2, Loading, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';

export default function PlotDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const plotId = Number(id);
  const { api } = useAuth();
  const router = useRouter();
  const [saved, setSaved] = useState(false);
  const plot = useLoad(() => api.plot(plotId));
  const scans = useLoad(() => api.reports(plotId));

  function confirmDelete() {
    Alert.alert('Delete this plot?', 'Past scans stay in your history, but will no longer be linked to a plot.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: async () => {
        try { await api.deletePlot(plotId); router.back(); } catch (e) { Alert.alert('Could not delete', e instanceof Error ? e.message : ''); }
      } },
    ]);
  }

  return (
    <Screen onRefresh={() => { plot.reload(); scans.reload(); }} refreshing={plot.refreshing}>
      {plot.error ? <Banner>{plot.error}</Banner> : null}
      {saved ? <Banner kind="ok">Plot updated.</Banner> : null}
      {plot.loading ? <Loading /> : plot.data ? (
        <>
          <PlotForm key={plot.data.id + String(saved)} initial={plot.data} submitLabel="Save changes" onSaved={() => { setSaved(true); plot.reload(); }} />
          <Button title="Scan a leaf from this plot" kind="secondary" onPress={() => router.push({ pathname: '/scan', params: { plotId: String(plotId) } })} />
          <H2>Scans in this plot</H2>
          {scans.data && scans.data.length === 0 ? <Empty title="No scans for this plot yet" /> : scans.data?.map((r) => <ReportCard key={r.id} report={r} />)}
          <Button title="Delete plot" kind="danger" onPress={confirmDelete} />
        </>
      ) : null}
    </Screen>
  );
}
