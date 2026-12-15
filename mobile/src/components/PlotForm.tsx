import React, { useEffect, useState } from 'react';
import { Banner, Button, Chips, Field, Picker } from './ui';
import { useAuth } from '../lib/auth';
import { STAGES } from '../lib/format';
import type { Plot } from '../lib/types';
import { Errors, hasErrors, validatePlot } from '../lib/validators';

/** Shared by "new plot" and "edit plot". */
export function PlotForm({ initial, submitLabel, onSaved }: {
  initial?: Plot; submitLabel: string; onSaved: (p: Plot) => void;
}) {
  const { api, user } = useAuth();
  const [districts, setDistricts] = useState<string[]>([]);
  const [v, setV] = useState({
    name: initial?.name ?? '', area: initial ? String(initial.area_hectares) : '', variety: initial?.rice_variety ?? '',
    stage: initial?.growth_stage ?? '', planting_date: initial?.planting_date ?? '',
    district: initial?.district ?? user?.district ?? '', village: initial?.village ?? '',
    notes: initial?.notes ?? '', status: initial?.status ?? 'active',
  });
  const [errors, setErrors] = useState<Errors>({});
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof v) => (t: string) => setV((o) => ({ ...o, [k]: t }));

  useEffect(() => { api.districts().then(setDistricts).catch(() => undefined); }, [api]);

  async function save() {
    setProblem(null);
    const e = validatePlot(v);
    setErrors(e);
    if (hasErrors(e)) return;
    setBusy(true);
    try {
      const body = {
        name: v.name.trim(), area_hectares: Number(v.area), rice_variety: v.variety.trim() || null,
        growth_stage: v.stage || null, planting_date: v.planting_date.trim() || null,
        district: v.district || null, village: v.village.trim() || null, notes: v.notes.trim() || null,
        status: v.status as Plot['status'],
      };
      onSaved(initial ? await api.updatePlot(initial.id, body) : await api.createPlot(body));
    } catch (err) {
      setProblem(err instanceof Error ? err.message : 'Could not save the plot.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {problem ? <Banner>{problem}</Banner> : null}
      <Field label="Plot name" value={v.name} onChangeText={set('name')} autoCapitalize="words" error={errors.name} placeholder="e.g. North field" />
      <Field label="Area (hectares)" value={v.area} onChangeText={set('area')} keyboardType="decimal-pad" error={errors.area} />
      <Field label="Rice variety (optional)" value={v.variety} onChangeText={set('variety')} autoCapitalize="words" placeholder="e.g. BRRI dhan28" />
      <Chips label="Growth stage" value={v.stage} options={STAGES} onChange={set('stage')} />
      <Field label="Planting date (optional)" value={v.planting_date} onChangeText={set('planting_date')} placeholder="YYYY-MM-DD" error={errors.planting_date} />
      <Picker label="District" value={v.district} options={districts} onChange={set('district')} />
      <Field label="Village (optional)" value={v.village} onChangeText={set('village')} autoCapitalize="words" />
      {initial ? <Chips label="Status" value={v.status} options={[['active', 'Active'], ['fallow', 'Fallow'], ['harvested', 'Harvested']]} onChange={(x) => x && set('status')(x)} /> : null}
      <Field label="Notes (optional)" value={v.notes} onChangeText={set('notes')} multiline autoCapitalize="sentences" />
      <Button title={submitLabel} onPress={save} loading={busy} />
    </>
  );
}
