package tsp.core;

/**
 * This is the class used by every strategy, every thread has an instance of this class
 * to maintain the current Tour. The strategies only difer in the way they assign lines i to the treads
 * So the code that evaluates one line is the same for every strategy, this way the strategies can be compares withouth any implementation bias.
 * 
 * Note: Each accumulator receives lines i in asceding order, also j is always ascending
 * so in case of tie, the loop already resolves ties in favor of smaller (i,j)
 * this way the result is deterministic, so it does not depend on the specific execution or strategy used.
 */
public final class MoveAccumulator {
    private int bestDelta = 0;
    private int bestI = -1;
    private int bestJ = -1;

    public void reset() {
        bestDelta = 0;
        bestI = -1;
        bestJ = -1;
    }

    /** For a certain row i, finds the best 2-opt move among all valid j 
     * if it is smaller than the one already saved in bestDelta, its the newBestDelta
     * otherwise everything stays the same.
     */
    public void scanRow(int[] t, Instance inst, int[] edgeLen, int i) {
        final int n = inst.n;
        final int a = t[i];
        final int b = t[i + 1];
        final int dAB = edgeLen[i];
        final int maxJ;
        
        if(i==0){    //2 edges cannot share a node ((t[n-1],t[0]) with (t[0],t[1]))
            maxJ = n - 1;
        } else{
            maxJ=n;
        }

        int lDelta = bestDelta;
        int lJ = -1;
        for (int j = i + 2; j < maxJ; j++) {
            int c = t[j];
            int next;
            if(j + 1 == n){
                next = 0;
            }else{
                next = j + 1;
            }

            int d = t[next];

            int delta = (inst.dist(a, c) + inst.dist(b, d)) - (dAB + edgeLen[j]);
            if (delta < lDelta) {
                lDelta = delta;
                lJ = j;
            }
        }
        if (lJ >= 0) {
            bestDelta = lDelta;
            bestI = i;
            bestJ = lJ;
        }
    }


    //Optimized mode of scanRow with Candidate Lists and Don't Look Bits 
    public void scanRowCandidates(int[] t, Instance inst, int[] edgeLen, int[] posInTour,
                                int[][] candidateList, boolean[] dontLook, int i) {
        final int cityA = t[i];
        if (dontLook != null && dontLook[cityA]) return;

        final int n = inst.n;
        final int dSucc = edgeLen[i];
        final int dPred = (i > 0) ? edgeLen[i - 1] : -1;   // -1 desativa para i == 0
        boolean improving = false;

        for (int c : candidateList[cityA]) {
            int dAC = inst.dist(cityA, c);
            if (dAC >= dSucc && dAC >= dPred) break;

            int pc = posInTour[c];

            // Sucessor: arestas i e pc
            if (dAC < dSucc) {
                int lo = -1, hi = -1;
                if (pc > i + 1)      { lo = i;  hi = pc; }
                else if (pc < i - 1) { lo = pc; hi = i;  }
                if (lo >= 0 && !(lo == 0 && hi == n - 1)) {
                    if (tryMove(t, inst, edgeLen, lo, hi)) improving = true;
                }
            }

            // Antecessor: arestas i-1 e pc-1
            if (dAC < dPred && pc >= 1) {
                int e1 = i - 1, e2 = pc - 1;
                int lo = Math.min(e1, e2), hi = Math.max(e1, e2);
                if (hi - lo >= 2 && !(lo == 0 && hi == n - 1)) {
                    if (tryMove(t, inst, edgeLen, lo, hi)) improving = true;
                }
            }
        }
        if (!improving && dontLook != null) dontLook[cityA] = true;
    }

    private boolean tryMove(int[] t, Instance inst, int[] edgeLen, int lo, int hi) {
        int n = inst.n;
        int next = hi + 1;
        if (next == n) next = 0;
        int delta = inst.dist(t[lo], t[hi]) + inst.dist(t[lo + 1], t[next])
                - edgeLen[lo] - edgeLen[hi];
        if (delta < 0) {
            offer(delta, lo, hi);
            return true;
        }
        return false;
    }

    //Stores the move if it is better; in case of ties: smaller i, then smaller j
    private void offer(int delta, int i, int j) {
        if (delta < bestDelta
                || (delta == bestDelta && bestI >= 0 && (i < bestI || (i == bestI && j < bestJ)))) {
            bestDelta = delta;
            bestI = i;
            bestJ = j;
        }
    }



    // Merges 2 accumulators
    public void merge(MoveAccumulator o) {
        if (o.bestI < 0) return;
        if (bestI < 0
                || o.bestDelta < bestDelta
                || (o.bestDelta == bestDelta && (o.bestI < bestI || (o.bestI == bestI && o.bestJ < bestJ)))) {
            bestDelta = o.bestDelta;
            bestI = o.bestI;
            bestJ = o.bestJ;
        }
    }

    public Move toMove() {
        return (bestI >= 0 && bestDelta < 0) ? new Move(bestI, bestJ, bestDelta) : Move.NONE;
    }
}
