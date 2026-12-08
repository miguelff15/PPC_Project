package tsp.core;

import java.util.Arrays;

public final class Tour {
    public final int[] tour; //tour[k] = city
    public final Instance instance;
    private int[] posIntour; // the reverse of tour (posIntour[city] = k)

    public Tour(Instance instance) {
        this.instance = instance;
        this.tour = new int[instance.n];
        for (int i = 0; i < instance.n; i++) {
            tour[i] = i;
        }
    }

    public Tour(Tour other) {
        this.instance = other.instance;
        this.tour = Arrays.copyOf(other.tour, other.tour.length);
        this.posIntour = (other.posIntour != null) ? other.posIntour.clone() : new int[instance.n];
        if (other.posIntour == null) updatePositions();
    }


    public void updatePositions() {
        if (posIntour == null || posIntour.length != instance.n) {
            posIntour = new int[instance.n];
        }
        for (int i = 0; i < tour.length; i++) {
            posIntour[tour[i]] = i;
        }
    }

    public int[] getPosIntour() {
        if (posIntour == null) updatePositions();
        return posIntour;
    }

    // Nearest Neighbor starting from city 0 (Used in RQ1 and RQ3)
    public void initNearestNeighbor() {
        int n = instance.n;
        boolean[] visited = new boolean[n];
        tour[0] = 0;
        visited[0] = true;

        for (int i = 1; i < n; i++) {
            int last = tour[i - 1];
            int bestNext = -1;
            int bestDist = Integer.MAX_VALUE;
            for (int candidate = 0; candidate < n; candidate++) {
                if (!visited[candidate]) {
                    int d = instance.dist(last, candidate);
                    if (d < bestDist) {
                        bestDist = d;
                        bestNext = candidate;
                    }
                }
            }
            tour[i] = bestNext;
            visited[bestNext] = true;
        }
    }

    // Nearest Neighbor starting from a given city (Used in RQ2)
    public void initNearestNeighborFrom(int startCity) {
        int n = instance.n;
        boolean[] visited = new boolean[n];
        tour[0] = startCity;
        visited[startCity] = true;

        for (int i = 1; i < n; i++) {
            int last = tour[i - 1];
            int bestNext = -1;
            int bestDist = Integer.MAX_VALUE;
            for (int candidate = 0; candidate < n; candidate++) {
                if (!visited[candidate]) {
                    int d = instance.dist(last, candidate);
                    if (d < bestDist) {
                        bestDist = d;
                        bestNext = candidate;
                    }
                }
            }
            tour[i] = bestNext;
            visited[bestNext] = true;
        }
        updatePositions();
    }


    public static int startCity(long baseSeed, long restart, int n) {
        return (int) Math.floorMod(baseSeed + restart * 7919L, (long) n);
    }


    // Apply 2-opt move
    public void applyMove(Move move) {
        int left = move.i + 1;
        int right = move.j;
        while (left < right) {
            int temp = tour[left];
            tour[left] = tour[right];
            tour[right] = temp;
            left++;
            right--;
        }
        updatePositions();
    }

    /** edgeLen[k] = dist(tour[k], tour[(k+1) % n]). 
     * Calculated one time per iteration: that saves 2 executions of 4 dist() for each pair (i,j) */
    public void fillEdgeLengths(int[] edgeLen) {
        int n = instance.n;
        for (int k = 0; k < n - 1; k++) {
            edgeLen[k] = instance.dist(tour[k], tour[k + 1]);
        }
        edgeLen[n - 1] = instance.dist(tour[n - 1], tour[0]);
    }

    // Calculate total tour cost
    public long computeTotalDistance() {
        long total = 0;
        int n = instance.n;
        for (int i = 0; i < n; i++) {
            total += instance.dist(tour[i], tour[(i + 1) % n]);
        }
        return total;
    }
}
