import { useCallback, useEffect, useState } from 'react';
import { Bot, Send, Sparkles } from 'lucide-react';
import { api } from '@/api/client';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input } from '@/components/ui/primitives';

const SAMPLE_QUESTIONS = [
  'Which switches are connected to the main router?',
  'Show all devices connected to VLAN 20',
  'Explain the configuration of the main router',
  'Which devices may be affected if the core switch fails?',
  'Show all offline network devices',
  'Generate a network infrastructure summary',
  'Check anomalies and predictive maintenance recommendations',
];

export function AiAssistantPage() {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [insights, setInsights] = useState(null);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    const [cRes, iRes] = await Promise.all([api.get('/ai/conversations'), api.get('/ai/insights')]);
    setConversations(cRes.data);
    setInsights(iRes.data);
    if (cRes.data.length > 0 && !activeConvId) {
      setActiveConvId(cRes.data[0].id);
      setMessages(cRes.data[0].messages || []);
    }
  }, [activeConvId]);

  useEffect(() => {
    load();
  }, [load]);

  const ask = async (promptText) => {
    const text = (promptText ?? question).trim();
    if (!text) return;
    setLoading(true);
    setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: 'user', content: text }]);
    if (!promptText) setQuestion('');

    try {
      const res = await api.post('/ai/ask', {
        question: text,
        conversation_id: activeConvId,
      });
      setActiveConvId(res.data.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: `ans-${Date.now()}`,
          role: 'assistant',
          content: res.data.answer,
          citations_json: res.data.citations,
          provider_used: res.data.provider_used,
        },
      ]);
      load();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Network Assistant</h1>
          <p className="text-xs text-muted-foreground">
            Grounded RAG assistant querying real organization devices, VLANs, configs, alerts, and NetworkX graphs.
          </p>
        </div>
        {insights && (
          <Badge variant="secondary">
            Provider: {insights.configured_provider === 'disabled' ? 'Local Deterministic RAG' : insights.configured_provider}
          </Badge>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-8 space-y-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <Bot className="h-4 w-4 text-primary" />
                Infrastructure Q&amp;A Console
              </CardTitle>
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setActiveConvId(null);
                  setMessages([]);
                }}
              >
                New Session
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {SAMPLE_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => ask(q)}
                    className="rounded-full border bg-background/60 px-2.5 py-1 text-[11px] text-muted-foreground hover:border-primary hover:text-foreground"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <div className="h-80 space-y-2.5 overflow-y-auto rounded-lg border bg-background/50 p-3 text-xs">
                {messages.length === 0 ? (
                  <p className="text-muted-foreground">
                    Ask a question or click one of the grounded queries above. Responses are strictly based on your organization&apos;s verified infrastructure data.
                  </p>
                ) : (
                  messages.map((m) => (
                    <div
                      key={m.id}
                      className={`rounded-lg p-3 ${
                        m.role === 'user' ? 'ml-12 bg-primary/15 text-foreground' : 'mr-8 border bg-card'
                      }`}
                    >
                      <p className="mb-1 text-[10px] font-semibold uppercase text-muted-foreground">
                        {m.role === 'user' ? 'Engineer' : `NetInfraX AI (${m.provider_used || 'rag'})`}
                      </p>
                      <p className="whitespace-pre-wrap">{m.content}</p>
                      {m.citations_json?.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {m.citations_json.map((c) => (
                            <Badge key={c} variant="secondary">{c}</Badge>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  ask();
                }}
                className="flex gap-2"
              >
                <Input
                  placeholder="Ask about your routers, switches, VLANs, outages, or configs..."
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
                <Button type="submit" disabled={loading}>
                  <Send className="h-4 w-4" />
                  {loading ? 'Analyzing...' : 'Ask'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        <div className="lg:col-span-4 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <Sparkles className="h-4 w-4 text-amber-400" />
                Anomalies &amp; Predictive Insights
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {insights?.anomalies?.length === 0 && insights?.predictive_recommendations?.length === 0 ? (
                <p className="text-muted-foreground">No telemetry anomalies detected yet (predictive checks activate once &ge;5 metric snapshots exist per device).</p>
              ) : (
                <>
                  {(insights?.anomalies || []).map((a, i) => (
                    <div key={i} className="rounded border border-amber-500/40 bg-amber-500/10 p-2">
                      <p className="font-semibold">{a.device} — {a.type}</p>
                      <p className="text-muted-foreground">{a.detail}</p>
                    </div>
                  ))}
                  {(insights?.predictive_recommendations || []).map((r, i) => (
                    <div key={i} className="rounded border p-2">
                      <p className="font-semibold">{r.device}</p>
                      <p className="text-muted-foreground">{r.recommendation}</p>
                    </div>
                  ))}
                </>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-sm">Past Sessions ({conversations.length})</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {conversations.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => {
                    setActiveConvId(c.id);
                    setMessages(c.messages || []);
                  }}
                  className={`block w-full truncate rounded border px-2.5 py-1.5 text-left ${
                    activeConvId === c.id ? 'border-primary bg-primary/10' : 'hover:bg-accent'
                  }`}
                >
                  {c.title}
                </button>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
