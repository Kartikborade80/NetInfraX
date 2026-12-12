import { useCallback, useEffect, useState } from 'react';
import { CalendarClock, Download, FileText, Plus, Trash2 } from 'lucide-react';
import { api } from '@/api/client';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Modal,
  Select,
} from '@/components/ui/primitives';

export function ReportsPage() {
  const [reportTypes, setReportTypes] = useState([]);
  const [reports, setReports] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [selectedType, setSelectedType] = useState('complete_infrastructure');
  const [exportFormat, setExportFormat] = useState('pdf');
  const [generating, setGenerating] = useState(false);

  const [showSchedule, setShowSchedule] = useState(false);
  const [schedForm, setSchedForm] = useState({
    name: '',
    report_type: 'complete_infrastructure',
    export_format: 'pdf',
    cadence: 'weekly',
    recipients: '',
  });

  const load = useCallback(async () => {
    const [tRes, rRes, sRes] = await Promise.all([
      api.get('/reports/types'),
      api.get('/reports'),
      api.get('/reports/schedules'),
    ]);
    setReportTypes(tRes.data.types || []);
    setReports(rRes.data);
    setSchedules(sRes.data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const generateNow = async (e) => {
    e.preventDefault();
    setGenerating(true);
    try {
      await api.post('/reports/generate', {
        report_type: selectedType,
        export_format: exportFormat,
      });
      await load();
    } finally {
      setGenerating(false);
    }
  };

  const downloadReport = async (rep) => {
    const res = await api.get(`/reports/${rep.id}/download`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${rep.report_type}.${rep.export_format}`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const createSchedule = async (e) => {
    e.preventDefault();
    await api.post('/reports/schedules', {
      name: schedForm.name,
      report_type: schedForm.report_type,
      export_format: schedForm.export_format,
      cadence: schedForm.cadence,
      recipient_emails: schedForm.recipients.split(',').map((s) => s.trim()).filter(Boolean),
    });
    setShowSchedule(false);
    setSchedForm({ name: '', report_type: 'complete_infrastructure', export_format: 'pdf', cadence: 'weekly', recipients: '' });
    load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Reports &amp; Documentation</h1>
          <p className="text-xs text-muted-foreground">
            Generate PDF, Excel (.xlsx), and CSV infrastructure, security, handover, and audit reports.
          </p>
        </div>
        <Button variant="outline" onClick={() => setShowSchedule(true)}>
          <CalendarClock className="h-4 w-4" />
          Schedule Email Report
        </Button>
      </div>

      <Card>
        <CardHeader><CardTitle className="text-sm">Generate On-Demand Report</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={generateNow} className="flex flex-wrap items-end gap-3 text-xs">
            <div className="flex-1 min-w-[240px]">
              <Label>Report Type (14 Supported Enterprise Templates)</Label>
              <Select value={selectedType} onChange={(e) => setSelectedType(e.target.value)}>
                {reportTypes.map((t) => (
                  <option key={t.key} value={t.key}>{t.label}</option>
                ))}
              </Select>
            </div>
            <div className="w-40">
              <Label>Format</Label>
              <Select value={exportFormat} onChange={(e) => setExportFormat(e.target.value)}>
                <option value="pdf">PDF (.pdf)</option>
                <option value="xlsx">Excel (.xlsx)</option>
                <option value="csv">CSV (.csv)</option>
              </Select>
            </div>
            <Button type="submit" disabled={generating}>
              <Plus className="h-4 w-4" />
              {generating ? 'Generating...' : 'Generate Report'}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="text-sm">Generated Reports ({reports.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {reports.length === 0 ? (
              <p className="text-muted-foreground">No reports generated yet.</p>
            ) : (
              reports.map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded border p-2.5">
                  <div className="flex items-center gap-2 min-w-0">
                    <FileText className="h-4 w-4 shrink-0 text-primary" />
                    <div className="truncate">
                      <p className="truncate font-semibold">{r.title}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {r.export_format.toUpperCase()} · {r.size_bytes} bytes · {new Date(r.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                  <Button size="sm" variant="outline" onClick={() => downloadReport(r)}>
                    <Download className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-sm">Scheduled Deliveries ({schedules.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {schedules.length === 0 ? (
              <p className="text-muted-foreground">No scheduled report deliveries configured.</p>
            ) : (
              schedules.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded border p-2.5">
                  <div>
                    <p className="font-semibold">{s.name}</p>
                    <p className="text-muted-foreground">
                      {s.report_type} ({s.export_format.toUpperCase()}) · {s.cadence} · {s.recipient_emails.join(', ')}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge>{s.is_enabled ? 'Enabled' : 'Paused'}</Badge>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.delete(`/reports/schedules/${s.id}`);
                        load();
                      }}
                      className="rounded p-1 text-muted-foreground hover:text-red-400"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Modal open={showSchedule} onClose={() => setShowSchedule(false)} title="Schedule Automated Report">
        <form onSubmit={createSchedule} className="space-y-3">
          <div>
            <Label>Schedule Name</Label>
            <Input required placeholder="Weekly Executive Handover" value={schedForm.name} onChange={(e) => setSchedForm({ ...schedForm, name: e.target.value })} />
          </div>
          <div>
            <Label>Report Type</Label>
            <Select value={schedForm.report_type} onChange={(e) => setSchedForm({ ...schedForm, report_type: e.target.value })}>
              {reportTypes.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Format</Label>
              <Select value={schedForm.export_format} onChange={(e) => setSchedForm({ ...schedForm, export_format: e.target.value })}>
                <option value="pdf">PDF</option>
                <option value="xlsx">Excel</option>
                <option value="csv">CSV</option>
              </Select>
            </div>
            <div>
              <Label>Cadence</Label>
              <Select value={schedForm.cadence} onChange={(e) => setSchedForm({ ...schedForm, cadence: e.target.value })}>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
              </Select>
            </div>
          </div>
          <div>
            <Label>Recipients (comma-separated emails)</Label>
            <Input required placeholder="noc@company.com, ciso@company.com" value={schedForm.recipients} onChange={(e) => setSchedForm({ ...schedForm, recipients: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowSchedule(false)}>Cancel</Button>
            <Button type="submit">Save Schedule</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
