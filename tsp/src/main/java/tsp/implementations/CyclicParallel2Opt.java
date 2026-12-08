package tsp.implementations;

import tsp.core.Instance;
import tsp.core.MoveAccumulator;


public final class CyclicParallel2Opt extends ParallelEvaluator {

    public CyclicParallel2Opt(int numThreads) {
        super(numThreads,false);
    }

    public CyclicParallel2Opt(int numThreads, boolean useOptimizations) {
        super(numThreads,useOptimizations);
    }

    @Override
    protected void scanRows(int threadId, int[] t, Instance inst, int[] edgeLen, 
                            int[] posInTour, int[][] candidateList, boolean[] dontLook, MoveAccumulator acc) {
        int totalRows = inst.n - 2;
        for (int i = threadId; i < totalRows; i += numThreads) {
            if(useOptimizations){
                acc.scanRowCandidates(t, inst, edgeLen, posInTour, candidateList, dontLook, i);
            }else{
                acc.scanRow(t, inst, edgeLen, i);
            }
        }
    }
}
