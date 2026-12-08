package tsp.benchmark;

import java.nio.file.Path;
import java.nio.file.Paths;

import org.openjdk.jmh.annotations.*;

import tsp.core.Evaluator;
import tsp.core.Instance;
import tsp.core.Tour;
import tsp.io.TSPLibParser;

@State(Scope.Benchmark)
public abstract class TspStateBase {

    protected abstract String strategy();
    protected abstract boolean optimized();
    protected abstract int threadCount();
    protected abstract String instanceName();

    public Instance instance;
    public Tour initialTour;
    public Tour work;
    public Evaluator evaluator;

    @Setup(Level.Trial)
    public void setupTrial() throws Exception {
        Path p = Paths.get(System.getProperty("tsp.data", "data"), instanceName() + ".tsp");
        instance = TSPLibParser.parseEuc2D(p);
        if (optimized()) {
            instance.buildCandidateLists(20);
        }
        initialTour = new Tour(instance);
        initialTour.initNearestNeighbor();
        evaluator = EvaluatorFactory.create(strategy(), threadCount(), optimized());
    }

    @Setup(Level.Invocation)
    public void setupInvocation() {
        work = new Tour(initialTour);   // fresh copy
    }

    @TearDown(Level.Trial)
    public void tearDownTrial() throws Exception {
        if (evaluator instanceof AutoCloseable c) {
            c.close();
        }
    }
}