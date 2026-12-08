package tsp.implementations;

import tsp.core.Evaluator;
import tsp.core.Move;
import tsp.core.MoveAccumulator;
import tsp.core.Tour;

public final class Sequential2Opt implements Evaluator {
    private final MoveAccumulator acc = new MoveAccumulator();
    private int[] edgeLen = new int[0];

    @Override
    public Move findBestMove(Tour tour) {
        int n = tour.instance.n;
        if (edgeLen.length != n) edgeLen = new int[n];
        tour.fillEdgeLengths(edgeLen);

        acc.reset();
        for (int i = 0; i < n - 2; i++) {
            acc.scanRow(tour.tour, tour.instance, edgeLen, i);
        }
        return acc.toMove();
    }
}
