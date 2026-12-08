package tsp.core;

import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;

import tsp.implementations.ParallelEvaluator;


public final class LocalSearch {
    private LocalSearch() {}

    public record Result(long finalCost, int iterations, boolean reachedTarget) {}

    public static Result run(Tour tour, Evaluator evaluator) {
        return run(tour, evaluator, false, 0, null);
    }

    public static Result run(Tour tour, Evaluator evaluator, boolean useDLB) {
        return run(tour, evaluator, useDLB, 0, null);
    }

    public static Result run(Tour tour, Evaluator evaluator, boolean useDLB,
                             long targetCost, AtomicBoolean stop) {
        int n = tour.instance.n;
        boolean[] dontLook = useDLB ? new boolean[n] : null;
        int iterations = 0;
        long cost = tour.computeTotalDistance();
        boolean justWoke = false;
        boolean reached = false;
        tour.updatePositions();

        while (true) {
            if (targetCost > 0 && cost <= targetCost) { reached = true; break; }
            if (stop != null && stop.get()) break;

            Move move;
            if (evaluator instanceof ParallelEvaluator pe) {
                move = pe.findBestMove(tour, dontLook);
            } else {
                move = evaluator.findBestMove(tour);
            }

            if (!move.isImprovement()) {
                if (!useDLB || justWoke) break;
                Arrays.fill(dontLook, false);
                justWoke = true;
                continue;
            }

            int vI = tour.tour[move.i];
            int vINext = tour.tour[move.i + 1];
            int vJ = tour.tour[move.j];
            int vJNext = tour.tour[(move.j + 1) % n];

            tour.applyMove(move);
            iterations++;
            cost += move.delta;
            justWoke = false;   

            if (useDLB) {
                dontLook[vI] = false;
                dontLook[vINext] = false;
                dontLook[vJ] = false;
                dontLook[vJNext] = false;
            }
        }
        return new Result(cost, iterations, reached);
    }
}