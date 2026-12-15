import { useRouter } from 'expo-router';
import React from 'react';
import { PlotForm } from '../../src/components/PlotForm';
import { Screen } from '../../src/components/ui';

export default function NewPlot() {
  const router = useRouter();
  return (
    <Screen>
      <PlotForm submitLabel="Save plot" onSaved={() => router.back()} />
    </Screen>
  );
}
