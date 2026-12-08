package tsp.implementations;

import tsp.core.Instance;
import tsp.core.MoveAccumulator;


public final class BlockParallel2Opt extends ParallelEvaluator {

    public BlockParallel2Opt(int numThreads) {
        super(numThreads, false);
    }


    public BlockParallel2Opt(int numThreads, boolean useOptimizations) {
        super(numThreads, useOptimizations);
    }


    @Override
    protected void scanRows(int threadId, int[] t, Instance inst, int[] edgeLen, 
                             int[] posInTour, int[][] candidateList, boolean[] dontLook, MoveAccumulator acc){
        int totalRows = inst.n - 2;
        int chunk = (totalRows + numThreads - 1) / numThreads;
        int start = threadId * chunk;
        int end = Math.min(start + chunk, totalRows);
        for (int i = start; i < end; i++) {
            
            if(useOptimizations){
                acc.scanRowCandidates(t, inst, edgeLen, posInTour, candidateList, dontLook, i);
            }else{
                acc.scanRow(t, inst, edgeLen, i);
            }

        }
    }
}
