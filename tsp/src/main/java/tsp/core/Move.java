package tsp.core;

public final class Move {
    public static final Move NONE = new Move(-1, -1, 0);

    public final int i;
    public final int j;
    public final int delta;

    public Move(int i, int j, int delta) {
        this.i = i;
        this.j = j;
        this.delta = delta;
    }

    public boolean isImprovement() {
        return delta < 0;
    }
}
