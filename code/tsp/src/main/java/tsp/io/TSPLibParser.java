package tsp.io;

import tsp.core.Instance;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public final class TSPLibParser {
    private TSPLibParser() {}

    public static Instance parseEuc2D(Path path) throws IOException {
        String name = path.getFileName().toString();
        int dimension = -1;
        double[] x = new double[0];
        double[] y = new double[0];
        int count = 0;
        boolean inCoords = false;

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty()) continue;            
                if (line.startsWith("EOF")) break;

                if (!inCoords) {
                    int colon = line.indexOf(':');
                    if (colon > 0) {
                        String key = line.substring(0, colon).trim();
                        String value = line.substring(colon + 1).trim();
                        switch (key) {
                            case "NAME" -> name = value;
                            case "DIMENSION" -> {
                                dimension = Integer.parseInt(value);
                                x = new double[dimension];
                                y = new double[dimension];
                            }
                            case "EDGE_WEIGHT_TYPE" -> {
                                if (!value.equals("EUC_2D")) {
                                    throw new IOException("EDGE_WEIGHT_TYPE não suportado: " + value);
                                }
                            }
                            default -> {}
                        }
                    } else if (line.startsWith("NODE_COORD_SECTION")) {
                        if (dimension < 0) throw new IOException("DIMENSION em falta antes de NODE_COORD_SECTION");
                        inCoords = true;
                    }
                    continue;
                }

                String[] tok = line.split("\\s+");
                if (tok.length < 3) throw new IOException("Linha de coordenadas inválida: " + line);
                if (count >= dimension) throw new IOException("Mais coordenadas do que DIMENSION=" + dimension);
                x[count] = Double.parseDouble(tok[1]);
                y[count] = Double.parseDouble(tok[2]);
                count++;
            }
        }

        if (dimension < 0) throw new IOException("DIMENSION em falta");
        if (count != dimension) {
            throw new IOException("DIMENSION=" + dimension + " mas foram lidas " + count + " coordenadas");
        }
        return new Instance(name, dimension, Arrays.copyOf(x, count), Arrays.copyOf(y, count));
    }
}
