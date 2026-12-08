# HOW TO RUN THE PROJECT AND SOME OTHER NOTES


## Notes about the code and the report:
-RQ2 p25 target values for each instance were calculated by executing ../code/tsp/src/main/java/tsp/benchmark/Calibration.java file.

-In processamento_RQ1 there are 4 files of rq1_machineX..json because the first group (block,cyclic and dynamic16) were run 
separately from the secondary group (chunk-sensitive) (dynamic32 and dynamic64), since each one of these takes many hours to run,
but they can be run all in one time (for each machine), and the python file is ready for both inputs (2 complete files or 4 files separated).

-tabela_rq2.py file in processamento/Processamento_RQ2 was used to create the latex table used in the report (Table 1).




## To run the benchmarks in linux: ##
-Close all the programs
-Power ubuntu performance mode
-CPU turbo boost disabled:
    To check if the CPU turbo boost is disabled: cat /sys/devices/system/cpu/cpufreq/boost
    If not run: echo 0 | sudo tee /sys/devices/system/cpu/cpufreq/boost
-Disable connections (WiFi and Bluetooth)

-In each machine:
    -Set the terminal to: code/tsp 
    -Run: mvn clean package (to compile the Java code)

    -For each Rq 1, 2 and 3
        -Run: taskset -c 0-15 java -jar target/benchmarks.jar RqX -rf json -rff rqX_machineY.json 2>&1 | tee rqX_machineY.log

            (where X in RqX is the number of the benchmark (1, 2 or 3) and Y is the number of the machine, in order to identify 
            the results from different machines later)
            Note: this tests take hours to run specially Rq1 which took about 14 hours and Rq2 about 8 hours in each one of the 2 machines used. Rq3 is much faster (less than an hour)


-After all the .json files are created, the next step is processing the data, in the following way:
    -Set the terminal to: processamento/Processamento_RQX (where X is 1,2 or 3) 
    -Copy/Move the .json files to that specific folder

    If RQ1 run: python3 process_RQ1.py --m1 rq1_maquina1.json--m2 rq1_maquina2.json --out resultados_rq1
    If RQ2 run: python3 process_RQ2.py --m1 rq2_maquina1.json --m2 rq2_maquina2.json --out resultados_rq2
    If RQ3 run: python3 process_RQ3.py --m1 rq3_maquina1.json --base-m1 rq1_maquina1.json --m2 rq3_maquina2.json --base-m2 rq1_maquina2.json --out resultados_rq3

-After executing this, in the resultados_rqX folder it will be created similar plots presented in the report and some other files that help to analyze the data (hypothesis tests in .csv files).

