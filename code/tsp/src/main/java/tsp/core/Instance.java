package tsp.core;

import java.util.Arrays;
import java.util.Comparator;

public final class Instance {
    public final String name;
    public final int n;
    public final double[] x;
    public final double[] y;


    private int[][] candidateList;
    
    public Instance(String name, int n, double[] x, double[] y) {
        this.name = name;
        this.n = n;
        this.x = x;
        this.y = y;
    }

    /**
     * EUC_2D Distance between 2 points.
     * int a, int b, are the indexes of points A and B in array x and y of this
     */
    public int dist(int a, int b) {
        double dx = x[a] - x[b];
        double dy = y[a] - y[b];
        return (int) (Math.sqrt(dx * dx + dy * dy) + 0.5);
    }


    /**
     * Prepare the candidate Lists with the k nearest neighboars of each city.
     */
    public void buildCandidateLists(int k) {
        int maxK = Math.min(k, n - 1);
        this.candidateList = new int[n][maxK];

        for (int i = 0; i < n; i++) {
            final int origin = i;
            Integer[] neighbors = new Integer[n - 1];
            int idx = 0;
            for (int j = 0; j < n; j++) {
                if (i != j) neighbors[idx++] = j;
            }

            Arrays.sort(neighbors, Comparator.comparingInt(j -> dist(origin, j)));

            for (int m = 0; m < maxK; m++) {
                this.candidateList[i][m] = neighbors[m];
            }
        }
    }

    public int[][] getCandidateList() {
        return candidateList;
    }
}
