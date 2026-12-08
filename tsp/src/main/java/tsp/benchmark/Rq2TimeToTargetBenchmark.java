package tsp.benchmark;

import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

import tsp.core.LocalSearch;
import tsp.core.Tour;
import tsp.implementations.ParallelMultiStart2Opt;


@BenchmarkMode(Mode.SingleShotTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 2, batchSize = 1)
@Measurement(iterations = 10, batchSize = 1)
@Fork(value = 3, jvmArgsAppend = {"-Xms4g", "-Xmx4g", "-XX:+UseParallelGC"})
public class Rq2TimeToTargetBenchmark {
    
    static final Map<String, Long> OPT = Map.of( //TSPLIB instances optimal tour costs
        "pr1002", 259_045L,
        "pr2392", 378_032L,
        "fnl4461", 182_566L,
        "rl5934", 556_045L
    );

    // p50,p25,p10 targets from running Calibration.java file
    static final Map<String, double[]> GAPS = Map.of(
        "pr1002", new double[]{4.95, 4.50, 3.82},
        "pr2392", new double[]{5.68, 5.38, 5.09},
        "fnl4461", new double[]{5.25, 5.20, 5.10},
        "rl5934", new double[]{4.99, 4.66, 4.46}
    );

    static final String[] LEVELS = {"p50", "p25", "p10"};

    static final long TIMEOUT_MS = 120_000;

    // Seed of each invocation = SEED_BASE + SEED_STEP * index
    static final long SEED_BASE = 12345L;
    static final long SEED_STEP = 100_003L;

    static long targetFor(String inst, String level) {
        double[] g = GAPS.get(inst);
        if (g == null) {
            throw new IllegalStateException("Sem gaps calibrados para " + inst + " em GAPS.");
        }
        int li = Arrays.asList(LEVELS).indexOf(level);
        return (long) Math.ceil(OPT.get(inst) * (1.0 + g[li] / 100.0));
    }

    @AuxCounters(AuxCounters.Type.EVENTS)
    @State(Scope.Thread)
    public static class Out {
        public long reached;          // reached the target
        public double timeToTargetMs; // if not, it stays as the timeout
        public long restarts;         // restarts done
    }

    //Intra-iteration
    @State(Scope.Benchmark)
    public static class IntraState extends TspStateBase {
        @Param({"pr1002", "pr2392", "fnl4461", "rl5934"})
        public String instanceName;

        @Param({"2", "4", "8", "16"})
        public int threads;

        @Param({"p25"})
        public String level;

        public long targetCost;
        public long seed;
        private int idx = 0;
        public ScheduledThreadPoolExecutor timer;

        @Setup(Level.Trial)
        public void setupTarget() {
            targetCost = targetFor(instanceName, level);
            timer = new ScheduledThreadPoolExecutor(1);
            timer.setRemoveOnCancelPolicy(true);
        }

        @Setup(Level.Invocation)
        public void nextSeed() {
            seed = SEED_BASE + SEED_STEP * idx++;
        }

        @TearDown(Level.Trial)
        public void closeTimer() {
            timer.shutdownNow();
        }

        @Override protected String strategy() { return "dynamic"; }
        @Override protected boolean optimized() { return false; }
        @Override protected int threadCount() { return threads; }
        @Override protected String instanceName() { return instanceName; }
    }

    // Inter-search
    @State(Scope.Benchmark)
    public static class MultiState extends TspStateBase {
        @Param({"pr1002", "pr2392", "fnl4461", "rl5934"})
        public String instanceName;

        @Param({"2", "4", "8", "16"})
        public int threads;

        @Param({"p25"})
        public String level;

        public long targetCost;
        public long seed;
        private int idx = 0;
        public ParallelMultiStart2Opt multi;

        @Setup(Level.Trial)
        public void setupMulti() {
            targetCost = targetFor(instanceName, level);
            multi = new ParallelMultiStart2Opt(threads);
        }

        @Setup(Level.Invocation)
        public void nextSeed() {
            seed = SEED_BASE + SEED_STEP * idx++;
        }

        @TearDown(Level.Trial)
        public void closeMulti() {
            multi.close();
        }

        @Override protected String strategy() { return "sequential"; }
        @Override protected boolean optimized() { return false; }
        @Override protected int threadCount() { return 1; }
        @Override protected String instanceName() { return instanceName; }
    }

    @Benchmark
    public void intraIteration(IntraState s, Out out, Blackhole bh) {
        AtomicBoolean stop = new AtomicBoolean(false);
        Tour route = s.work;
        long restarts = 0;
        boolean reached = false;
        long hitNs = 0;

        long startNs = System.nanoTime();
        ScheduledFuture<?> timeout = s.timer.schedule(() -> stop.set(true), TIMEOUT_MS, TimeUnit.MILLISECONDS);

        while (!stop.get() && !reached) {
            route.initNearestNeighborFrom(Tour.startCity(s.seed, restarts, s.instance.n));
            restarts++;
            LocalSearch.Result r = LocalSearch.run(route, s.evaluator, false, s.targetCost, stop);
            if (r.reachedTarget()) {
                reached = true;
                hitNs = System.nanoTime();
            }
            bh.consume(r);
        }
        timeout.cancel(false);

        out.reached = reached ? 1 : 0;
        out.timeToTargetMs = reached ? (hitNs - startNs) / 1_000_000.0 : TIMEOUT_MS;
        out.restarts = restarts;
    }

    @Benchmark
    public void interSearch(MultiState s, Out out, Blackhole bh) {
        var r = s.multi.runIndependentRuns(s.instance, s.targetCost, s.seed, TIMEOUT_MS);
        boolean reached = !Double.isNaN(r.timeToTargetMs());
        out.reached = reached ? 1 : 0;
        out.timeToTargetMs = reached ? r.timeToTargetMs() : TIMEOUT_MS;
        out.restarts = r.totalRestarts();
        bh.consume(r);
    }
}