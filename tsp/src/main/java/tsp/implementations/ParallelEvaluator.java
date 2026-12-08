package tsp.implementations;

import tsp.core.Evaluator;
import tsp.core.Instance;
import tsp.core.Move;
import tsp.core.MoveAccumulator;
import tsp.core.Tour;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * A common skeleton for parallel strategies. Subclasses implement only scanRows():
 * which rows 'i' each thread evaluates. Everything else (pool, tasks, accumulators, 
 * reduction, exception handling, shutdown) is identical, ensuring a fair comparison.
 *
 * Synchronization: Submitting tasks to the executor and waiting for the Futures 
 * establishes a 'happens-before' relationship in both directions
 */
public abstract class ParallelEvaluator implements Evaluator, AutoCloseable {

    protected final int numThreads;
    protected final boolean useOptimizations; //dont look bits e candidatelists
    private final ExecutorService executor;
    private final MoveAccumulator[] accumulators;
    private final List<Callable<Void>> tasks;
    private boolean[] currentDontLook;
    private int[] currentPos;
    private int[][] currentCandidates;

    // Current state
    private int[] edgeLen = new int[0];
    private Tour currentTour;


    protected ParallelEvaluator(int numThreads){
        this(numThreads, false);
    }



    @SuppressWarnings("this-escape")
    protected ParallelEvaluator(int numThreads, boolean useOptimizations) {
        if (numThreads < 1) throw new IllegalArgumentException("numThreads >= 1");
        this.numThreads = numThreads;
        this.useOptimizations=useOptimizations;
        AtomicInteger counter = new AtomicInteger();
        this.executor = Executors.newFixedThreadPool(numThreads, r -> {
            Thread th = new Thread(r, "tsp-worker-" + counter.getAndIncrement());
            th.setDaemon(true);
            return th;
        });

        this.accumulators = new MoveAccumulator[numThreads];
        this.tasks = new ArrayList<>(numThreads);
        for (int tid = 0; tid < numThreads; tid++) {
            final int id = tid;
            accumulators[id] = new MoveAccumulator();
            tasks.add(() -> {
                Tour tour = currentTour;
                scanRows(id, tour.tour, tour.instance, edgeLen,
                        currentPos, currentCandidates, currentDontLook, accumulators[id]);
                return null;
            });
        }
    }

    // Evaluates the rows i assigned to thread 'threadId' (in increasing order of i). Total number of rows = n - 2.
    protected abstract void scanRows(int threadId, int[] t, Instance inst, int[] edgeLen, 
                                     int[] posIntour, int[][] candidateList, boolean[] dontLook, 
                                     MoveAccumulator acc);


    //Called once per iteration, before launching the tasks
    protected void beginIteration(int totalRows) {}
    

    @Override
    public final Move findBestMove(Tour tour) {
        return findBestMove(tour, null);
    }

    public final Move findBestMove(Tour tour, boolean[] dontLook) {
        int n = tour.instance.n;
        if (edgeLen.length != n) edgeLen = new int[n];
        tour.fillEdgeLengths(edgeLen);
        currentTour = tour;

        if (useOptimizations) {
            currentPos = tour.getPosIntour();
            currentCandidates = tour.instance.getCandidateList();
            currentDontLook = dontLook;
        } else {
            currentPos = null;
            currentCandidates = null;
            currentDontLook = null;   
        }

        for (MoveAccumulator a : accumulators) a.reset();
        beginIteration(n - 2);

        try {
            List<Future<Void>> futures = executor.invokeAll(tasks);
            for (Future<Void> f : futures) f.get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt(); 
            throw new IllegalStateException("Avaliação paralela interrompida", e);
        } catch (ExecutionException e) {
            throw new IllegalStateException("Erro numa tarefa de avaliação", e.getCause());
        }

        MoveAccumulator global = accumulators[0];
        for (int k = 1; k < numThreads; k++) global.merge(accumulators[k]);
        return global.toMove();
    }


    
    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(10, TimeUnit.SECONDS);
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
