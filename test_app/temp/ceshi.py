import json
import os
import sys
import time


def test(nf, jcsj):
    print(nf, jcsj)
    time.sleep(10)
    print([nf + jcsj, jcsj + nf])
    return [nf + jcsj, jcsj + nf]


if __name__ == '__main__':

    data = json.load(sys.stdin)
    print(data)
    nf = data.get('nf')
    jcsj = data.get('jcsj')
    test(nf, jcsj)
    # os.system("/data/fengyy/houmengfei_env/GEE/gee_env_env/bin/python3.9 /data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/TabulateArea.py")

