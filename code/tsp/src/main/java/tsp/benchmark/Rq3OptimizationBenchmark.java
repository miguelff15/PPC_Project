package tsp.benchmark;

import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

import tsp.core.LocalSearch;

@BenchmarkMode(Mode.SingleShotTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 2, batchSize = 1)
@Measurement(iterations = 10, batchSize = 1)
@Fork(value = 3, jvmArgsAppend = {"-Xms4g", "-Xmx4g", "-XX:+UseParallelGC"})
public class Rq3OptimizationBenchmark {

    @AuxCounters(AuxCounters.Type.EVENTS)
    @State(Scope.Thread)
    public static class Out {
        public long finalCost;
        public long iterations;
    }

    @State(Scope.Benchmark)
    public static class OptState extends TspStateBase {
        @Param({"pr1002", "pr2392", "fnl4461", "rl5934"})
        public String instanceName;
        @Param({"1", "2", "4", "8", "16"})
        public int threads;
        @Param({"block","cyclic", "dynamic","dynamic32","dynamic64"})
        public String strategy;
        @Param({"true"})
        public boolean optimized;

        @Override protected String strategy() { return strategy; }
        @Override protected boolean optimized() { return optimized; }
        @Override protected int threadCount() { return threads; }
        @Override protected String instanceName() { return instanceName; }
    }

    @Benchmark
    public void run(OptState s, Out out, Blackhole bh) {
        LocalSearch.Result r = LocalSearch.run(s.work, s.evaluator, s.optimized);
        out.finalCost = r.finalCost();
        out.iterations = r.iterations();
        bh.consume(r);
    }
}