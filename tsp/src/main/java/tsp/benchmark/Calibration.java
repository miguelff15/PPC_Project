package tsp.benchmark;

import tsp.core.*;
import tsp.implementations.*;
import tsp.io.TSPLibParser;

import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Target RQ2 calibration
 * Runs K 2-opt searches per instance, each one starting with NN with a different initial city and calculates
 * p10,p25 and p50
 */
public class Calibration {

    private static final String DATA_DIR = System.getProperty("tsp.data", "data");

    private static final Map<String, Long> OPT = Map.of( //optimum best of each instance. 
                                                        // (https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/tsp/TSP-BEST.html)
        "pr1002", 259_045L,
        "pr2392", 378_032L,
        "fnl4461", 182_566L,
        "rl5934", 556_045L
    );

    // Number of searches per instance
    private static final Map<String, Integer> RUNS = Map.of(
        "pr1002", 30,
        "pr2392", 30,
        "fnl4461", 20,
        "rl5934", 20
    );

    private static final String[] INSTANCES = {"pr1002", "pr2392", "fnl4461", "rl5934"};

    private static final int NUM_THREADS = 16;
    private static final long CALIBRATION_SEED = 99_991L;          // different from seed test
    private static final double[] QUANTILES = {0.50, 0.25, 0.10};  // p50, p25 and p10 respectively

    public static void main(String[] args) throws Exception {
        String[] instances = args.length > 0 ? args : INSTANCES;
        Map<String, double[]> results = new LinkedHashMap<>();
        List<String> skipped = new ArrayList<>();

        for (String name : instances) {
            Path filePath = Paths.get(DATA_DIR, name + ".tsp");
            if (!filePath.toFile().exists() || !OPT.containsKey(name)) {
                System.err.println("Instância ignorada (sem ficheiro ou sem ótimo): " + name);
                skipped.add(name);
                continue;
            }

            Instance instance = TSPLibParser.parseEuc2D(filePath);
            long opt = OPT.get(name);
            int runs = RUNS.getOrDefault(name, 20);

            System.out.printf("%n=========== %s (N = %d) | %d pesquisas | %d threads | ótimo %d ===========%n",
                    instance.name, instance.n, runs, NUM_THREADS, opt);

            double[] gaps = calibrate(instance, opt, runs);
            results.put(name, gaps);
        }

        printPasteLines(results);
    }

    // Returns {gap p50, gap p25, gap p10} (in %).
    private static double[] calibrate(Instance instance, long opt, int runs) {
        long[] costs = new long[runs];
        long totalStart = System.nanoTime();

        try (ParallelEvaluator ev = new DynamicParallel2Opt(NUM_THREADS, 16)) {
            Tour route = new Tour(instance);
            for (int k = 0; k < runs; k++) {
                long t0 = System.nanoTime();
                route.initNearestNeighborFrom(Tour.startCity(CALIBRATION_SEED, k, instance.n));
                LocalSearch.Result r = LocalSearch.run(route, ev, false, 0L, null);
                costs[k] = r.finalCost();
                System.out.printf("  k=%2d  gap=%5.2f%%  iter=%5d  tempo=%9.1f ms%n",
                        k, gap(r.finalCost(), opt), r.iterations(), (System.nanoTime() - t0) / 1_000_000.0);
            }
        }

        Arrays.sort(costs);
        long distinct = Arrays.stream(costs).distinct().count();
        double totalS = (System.nanoTime() - totalStart) / 1e9;

        double[] out = new double[QUANTILES.length];
        for (int i = 0; i < QUANTILES.length; i++) {
            out[i] = gap(costs[(int) (QUANTILES[i] * (runs - 1))], opt);
        }

        System.out.printf("Resumo: min=%.2f%%  p10=%.2f%%  p25=%.2f%%  mediana=%.2f%%  max=%.2f%%%n",
                gap(costs[0], opt), out[2], out[1], out[0], gap(costs[runs - 1], opt));
        System.out.printf("Custos distintos: %d/%d%s | tempo total: %.1f s%n",
                distinct, runs,
                distinct < runs * 0.8 ? "" : "",
                totalS);
        return out;
    }

    private static void printPasteLines(Map<String, double[]> results) {
        if (results.isEmpty()) return;

        System.out.println("({p50, p25, p10}):");
        for (Map.Entry<String, double[]> e : results.entrySet()) {
            double[] g = e.getValue();
            System.out.printf(Locale.ROOT, "        \"%s\", new double[]{%.2f, %.2f, %.2f},%n",
                    e.getKey(), g[0], g[1], g[2]);
        }
    }

    private static double gap(long cost, long opt) {
        return 100.0 * (cost - opt) / opt;
    }
}