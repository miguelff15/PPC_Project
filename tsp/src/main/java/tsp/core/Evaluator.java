package tsp.core;

@FunctionalInterface
public interface Evaluator {
    /**
     * Evaluates upper-triangular i<j space and returns the best Move or Move.NONE.
     * In case of tie, it returns the smaller (i,j)
     */
    Move findBestMove(Tour tour);
}


