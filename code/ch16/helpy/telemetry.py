"""16장: 헬피의 추적(trace)과 지표(metric)를 OpenTelemetry로 내보낸다.

OTEL_EXPORTER_OTLP_ENDPOINT가 있을 때만 켜진다. 없으면 아무것도 보내지 않는다(노트북에서 혼자 돌릴 때).
이름은 OpenTelemetry의 GenAI 약속(semantic conventions, 2026년 11월 기준 Development 단계)을 따른다.
"""
import os

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

ON = "OTEL_EXPORTER_OTLP_ENDPOINT" in os.environ

# 에이전트의 답은 수십 초가 걸리기도 하므로, 시간 칸(버킷)을 2분까지 나눈다. 헬피가 자주 걸리는 1~10초는 촘촘히
SLOW = ExplicitBucketHistogramAggregation([0.5, 1, 2, 3, 4, 6, 8, 10, 15, 20, 30, 45, 60, 90, 120])

if ON:
    resource = Resource.create()          # OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES를 읽는다
    tracing = TracerProvider(resource=resource)
    tracing.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))   # 모아서 보낸다
    trace.set_tracer_provider(tracing)
    reader = PeriodicExportingMetricReader(OTLPMetricExporter())         # 주기는 OTEL_METRIC_EXPORT_INTERVAL
    views = [View(instrument_name="http.server.request.duration", aggregation=SLOW),
             View(instrument_name="gen_ai.client.inference.duration", aggregation=SLOW),
             View(instrument_name="gen_ai.execute_tool.duration", aggregation=SLOW)]
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader], views=views))
    RedisInstrumentor().instrument()      # Redis 명령마다 작은 구간이 저절로 생긴다

tracer = trace.get_tracer("helpy")
meter = metrics.get_meter("helpy")

claude_seconds = meter.create_histogram(
    "gen_ai.client.inference.duration", unit="s", description="Claude 호출 한 번에 걸린 시간")
input_tokens = meter.create_counter(
    "gen_ai.client.inference.usage.input_tokens", unit="{token}", description="Claude에 보낸 입력 토큰")
output_tokens = meter.create_counter(
    "gen_ai.client.inference.usage.output_tokens", unit="{token}", description="Claude가 쓴 출력 토큰")
tool_seconds = meter.create_histogram(
    "gen_ai.execute_tool.duration", unit="s", description="도구 한 번에 걸린 시간")


def instrument(app):
    """웹 요청마다 구간과 지표가 저절로 생기게 한다. 건강 검진(/health)은 뺀다."""
    if ON:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        FastAPIInstrumentor.instrument_app(app, excluded_urls="health",
                                           exclude_spans=["receive", "send"])   # 너무 잘게 쪼갠 구간은 뺀다


def trace_id():
    """지금 처리 중인 요청의 추적 번호(32자리 16진수). 꺼져 있으면 빈 글자."""
    ctx = trace.get_current_span().get_span_context()
    return format(ctx.trace_id, "032x") if ctx.is_valid else ""
