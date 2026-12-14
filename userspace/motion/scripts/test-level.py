import math,runpy
level=runpy.run_path('desktop/dds-motion-level')['baseline']
units=runpy.run_path('desktop/dds-imu')['game_units']
samples=['accel -2.413 -.242 8.952','gyro .001 -.002 -.002']*150
assert level(samples)['accel']==[-2.413,-.242,-.85465]
for invalid in (samples[:60],samples+['gyro nan 0 0'],samples+['accel 10 0 0']*50,
                ['accel 8 0 4','gyro 0 0 0']*150):
    try: level(invalid)
    except ValueError: pass
    else: raise AssertionError('invalid calibration accepted')
assert units('accel',9.80665)==10000 and units('gyro',-math.pi)==-18000
print('IMU units, stationary correction and rejection tests OK')
