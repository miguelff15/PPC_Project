package tsp.benchmark;

import tsp.core.Evaluator;
import tsp.implementations.*;

public final class EvaluatorFactory {
    private EvaluatorFactory() {}

    public static Evaluator create(String strategy, int threads, boolean optimized) {
        return switch (strategy) {
            case "sequential" -> new Sequential2Opt();
            case "block"      -> new BlockParallel2Opt(threads, optimized);
            case "cyclic"     -> new CyclicParallel2Opt(threads, optimized);
            case "dynamic"    -> new DynamicParallel2Opt(threads, DynamicParallel2Opt.DEFAULT_CHUNK, optimized); //dynamic16
            case "dynamic32"  -> new DynamicParallel2Opt(threads, 32, optimized);
            case "dynamic64"  -> new DynamicParallel2Opt(threads, 64, optimized);
            default -> throw new IllegalArgumentException("Unknown strategy: " + strategy);
        };
    }
}