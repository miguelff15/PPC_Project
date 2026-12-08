package tsp.benchmark;

import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

import tsp.core.Instance;
import tsp.io.TSPLibParser;

@BenchmarkMode(Mode.SingleShotTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 2, batchSize = 1)
@Measurement(iterations = 10, batchSize = 1)
@Fork(value = 3, jvmArgsAppend = {"-Xms4g", "-Xmx4g", "-XX:+UseParallelGC"})
public class CandidateListInitBenchmark {

    @State(Scope.Benchmark)
    public static class InitState {
        @Param({"pr1002", "pr2392", "fnl4461", "rl5934"})
        public String instanceName;

        public Path tspPath;
        public Instance instance;

        @Setup(Level.Trial)
        public void setupTrial() {
            tspPath = Paths.get(System.getProperty("tsp.data", "data"), instanceName + ".tsp");
        }

        @Setup(Level.Invocation)
        public void setupInvocation() throws Exception {
            instance = TSPLibParser.parseEuc2D(tspPath);
        }
    }

    @Benchmark
    public void buildCandidateLists(InitState s, Blackhole bh) {
        s.instance.buildCandidateLists(20);
        bh.consume(s.instance);
    }
}