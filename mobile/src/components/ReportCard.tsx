import { useRouter } from 'expo-router';
import React from 'react';
import { Image, Text, View } from 'react-native';
import { useAuth } from '../lib/auth';
import { dateTime, pct, STATUS_TEXT } from '../lib/format';
import { colors, diseaseColor } from '../lib/theme';
import type { Report } from '../lib/types';
import { Badge, Card } from './ui';

/** One row of the history list / dashboard. */
export function ReportCard({ report }: { report: Report }) {
  const router = useRouter();
  const { api } = useAuth();
  const key = report.final.disease_key;
  return (
    <Card onPress={() => router.push({ pathname: '/report/[id]', params: { id: String(report.id) } })}>
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <Image source={api.imageSource(report.id)} style={{ width: 72, height: 72, borderRadius: 10, backgroundColor: '#e3e9e2' }} />
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={{ fontSize: 16, fontWeight: '700', color: diseaseColor[key] ?? colors.text }}>
            {report.final.disease_name}
          </Text>
          <Text style={{ color: colors.muted, fontSize: 13 }}>
            {report.final.source === 'agronomist' ? 'Confirmed by an agronomist' : `AI confidence ${pct(report.ai.confidence)}`}
          </Text>
          <Text style={{ color: colors.muted, fontSize: 12 }}>
            {dateTime(report.created_at)}{report.plot ? ` · ${report.plot.name}` : ''}
          </Text>
          {report.status !== 'ai_result' ? <Badge text={STATUS_TEXT[report.status]} color={report.status === 'agronomist_answered' ? colors.ok : colors.warn} /> : null}
        </View>
      </View>
    </Card>
  );
}
