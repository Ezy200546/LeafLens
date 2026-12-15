import React from 'react';
import { ReportCard } from '../../src/components/ReportCard';
import { Banner, Empty, Loading, Screen, useLoad } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';

export default function History() {
  const { api } = useAuth();
  const { data, error, loading, refreshing, reload } = useLoad(() => api.reports());
  return (
    <Screen onRefresh={reload} refreshing={refreshing}>
      {error ? <Banner>{error}</Banner> : null}
      {loading ? <Loading /> : data && data.length === 0 ? (
        <Empty title="No diagnoses yet" hint="Every scan you make is saved here." />
      ) : data?.map((r) => <ReportCard key={r.id} report={r} />)}
    </Screen>
  );
}
