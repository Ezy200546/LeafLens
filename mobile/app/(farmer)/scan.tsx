import * as ImagePicker from 'expo-image-picker';
import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { Image, View } from 'react-native';
import { Banner, Button, Card, Chips, Field, H2, P, Screen } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { ApiError } from '../../src/lib/api';
import { scanProblem } from '../../src/lib/format';
import type { ModelStatus, PickedFile, Plot } from '../../src/lib/types';

export default function Scan() {
  const { api } = useAuth();
  const router = useRouter();
  const params = useLocalSearchParams<{ plotId?: string }>();
  const [photo, setPhoto] = useState<PickedFile | null>(null);
  const [plots, setPlots] = useState<Plot[]>([]);
  const [plotId, setPlotId] = useState<string>(params.plotId ?? '');
  const [notes, setNotes] = useState('');
  const [model, setModel] = useState<ModelStatus | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.plots().then(setPlots).catch(() => undefined);
    api.modelStatus().then(setModel).catch(() => undefined);
  }, [api]);
  useEffect(() => { if (params.plotId) setPlotId(params.plotId); }, [params.plotId]);

  function take(result: ImagePicker.ImagePickerResult) {
    if (result.canceled || !result.assets?.[0]) return;
    const a = result.assets[0];
    setPhoto({ uri: a.uri, name: a.fileName ?? 'leaf.jpg', type: a.mimeType ?? 'image/jpeg' });
    setProblem(null);
  }

  async function camera() {
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) { setProblem('Camera permission is off. Allow it in the phone settings, or choose a photo from the gallery.'); return; }
    take(await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 0.8 }));
  }

  async function gallery() {
    const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) { setProblem('Photo access is off. Allow it in the phone settings.'); return; }
    take(await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.8 }));
  }

  async function analyse() {
    if (!photo) return;
    setBusy(true);
    setProblem(null);
    try {
      const r = await api.scan(photo, plotId ? Number(plotId) : null, notes.trim() || undefined);
      setPhoto(null);
      setNotes('');
      router.push({ pathname: '/report/[id]', params: { id: String(r.id) } });
    } catch (e) {
      if (e instanceof ApiError) setProblem(scanProblem(e.status, e.code, e.extra, e.message));
      else setProblem('Something went wrong.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      {model && !model.available ? (
        <Banner kind="warn">
          The trained disease model is not installed on the server, so a scan cannot be analysed yet. You can prepare photos, but no diagnosis will be made until the model is added.
        </Banner>
      ) : null}
      {problem ? <Banner>{problem}</Banner> : null}

      <Card>
        <H2>1. Photograph one leaf</H2>
        <P muted>Hold the leaf flat in daylight, fill the frame, keep it in focus.</P>
        {photo ? (
          <Image source={{ uri: photo.uri }} style={{ width: '100%', height: 260, borderRadius: 12, marginVertical: 12, backgroundColor: '#e3e9e2' }} resizeMode="cover" />
        ) : null}
        <Button title="Take a photo" onPress={camera} />
        <Button title="Choose from gallery" kind="secondary" onPress={gallery} />
      </Card>

      {plots.length > 0 ? (
        <Chips label="2. Which plot? (optional)" value={plotId} options={plots.map((p) => [String(p.id), p.name])} onChange={setPlotId} />
      ) : null}
      <Field label="Notes (optional)" value={notes} onChangeText={setNotes} multiline autoCapitalize="sentences" placeholder="What did you notice in the field?" />
      <View style={{ height: 4 }} />
      <Button title="Analyse leaf" onPress={analyse} disabled={!photo} loading={busy} />
    </Screen>
  );
}
