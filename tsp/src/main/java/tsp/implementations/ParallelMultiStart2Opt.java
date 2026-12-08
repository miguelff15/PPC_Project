package tsp.implementations;

import tsp.core.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class ParallelMultiStart2Opt implements AutoCloseable {

    private final int numThreads;
    private final ThreadPoolExecutor executor;

    public ParallelMultiStart2Opt(int numThreads) {
        this.numThreads = numThreads;
        this.executor = (ThreadPoolExecutor) Executors.newFixedThreadPool(numThreads);
        this.executor.prestartAllCoreThreads();
    }

    /**
     * bestCost = best cost among complete searches (-1 if none completed).
     * timeToTargetMs = NaN if the target was not reached.
     */
    public record MultiStartResult(long bestCost, double timeToTargetMs, int winnerThread, long totalRestarts) {}

    /**
     * Executes N independent runs in parallel, with restarts, until a thread reaches
     * targetCost or the timeout expires. If targetCost <= 0, each thread performs a single search.
     */
    public MultiStartResult runIndependentRuns(Instance instance, long targetCost,
                                               long baseSeed, long timeoutMs) {
        final AtomicBoolean stop = new AtomicBoolean(false);
        final AtomicLong bestCost = new AtomicLong(Long.MAX_VALUE);
        final AtomicLong hitNs = new AtomicLong(-1);
        final AtomicInteger winner = new AtomicInteger(-1);
        final AtomicLong totalRestarts = new AtomicLong(0);

        final long startNs = System.nanoTime();
        final long deadlineNs = startNs + timeoutMs * 1_000_000L;

        List<Future<?>> futures = new ArrayList<>(numThreads);
        for (int tid = 0; tid < numThreads; tid++) {
            final int threadId = tid;
            futures.add(executor.submit(() -> {
                Sequential2Opt seq = new Sequential2Opt();
                Tour tour = new Tour(instance);   
                long localRestarts = 0;

                for (long k = 0; !stop.get(); k++) {
                    tour.initNearestNeighborFrom(
                            Tour.startCity(baseSeed, threadId + k * numThreads, instance.n));
                    localRestarts++;

                    LocalSearch.Result r = LocalSearch.run(tour, seq, false, targetCost, stop);

                    boolean interrupted = !r.reachedTarget() && stop.get();
                    if (!interrupted) {
                        bestCost.accumulateAndGet(r.finalCost(), Math::min);
                    }

                    if (r.reachedTarget() && stop.compareAndSet(false, true)) {
                        hitNs.set(System.nanoTime());
                        winner.set(threadId);
                    }
                    if (targetCost <= 0) break;
                }
                totalRestarts.addAndGet(localRestarts);
            }));
        }

        try {
            for (Future<?> f : futures) {
                long remaining = Math.max(0, deadlineNs - System.nanoTime());
                try {
                    f.get(remaining, TimeUnit.NANOSECONDS);
                } catch (TimeoutException e) {
                    stop.set(true);   // timeout: tells the other threads to stop
                    f.get();
                }
            }
        } catch (InterruptedException e) {
            stop.set(true);
            Thread.currentThread().interrupt();
            throw new RuntimeException("Multi-start interrompido", e);
        } catch (ExecutionException e) {
            stop.set(true);
            throw new RuntimeException("Erro numa thread do multi-start", e.getCause());
        }

        double ttt = hitNs.get() > 0 ? (hitNs.get() - startNs) / 1_000_000.0 : Double.NaN;
        long best = bestCost.get() == Long.MAX_VALUE ? -1 : bestCost.get();
        return new MultiStartResult(best, ttt, winner.get(), totalRestarts.get());
    }

    @Override
    public void close() {
        executor.shutdownNow();
    }
}