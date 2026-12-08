package tsp.implementations;

import tsp.core.Instance;
import tsp.core.MoveAccumulator;

import java.util.concurrent.atomic.AtomicInteger;


public final class DynamicParallel2Opt extends ParallelEvaluator {

    public static final int DEFAULT_CHUNK = 16;

    private final int chunkSize;
    private final AtomicInteger nextRow = new AtomicInteger();

    public DynamicParallel2Opt(int numThreads) {
        this(numThreads, DEFAULT_CHUNK);
    }

    public DynamicParallel2Opt(int numThreads, int chunkSize) {
        super(numThreads);
        if (chunkSize < 1) throw new IllegalArgumentException("chunkSize >= 1");
        this.chunkSize = chunkSize;
    }



    public DynamicParallel2Opt(int numThreads, int chunkSize, boolean useOptimizations) {
        super(numThreads,useOptimizations);
        if (chunkSize < 1) throw new IllegalArgumentException("chunkSize >= 1");
        this.chunkSize = chunkSize;
    }

    @Override
    protected void beginIteration(int totalRows) {
        nextRow.set(0);
    }
    
    @Override
    protected void scanRows(int threadId, int[] t, Instance inst, int[] edgeLen, 
                             int[] posInTour, int[][] candidateList, boolean[] dontLook, MoveAccumulator acc) {
        int totalRows = inst.n - 2;
        int start;

        while ((start = nextRow.getAndAdd(chunkSize)) < totalRows) {
            int end = Math.min(start + chunkSize, totalRows);
            for (int i = start; i < end; i++) {
                
                if (useOptimizations) {
                    acc.scanRowCandidates(t, inst, edgeLen, posInTour, candidateList, dontLook, i);
                } else {
                    acc.scanRow(t, inst, edgeLen, i);
                }
            }
        }
    }
}
