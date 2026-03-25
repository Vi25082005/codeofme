#ifndef DRIVERS_MPU6050_H_
#define DRIVERS_MPU6050_H_

#include <stdint.h>
#include <stdbool.h>

typedef struct
{
    double roll;
    double pitch;
    double yaw;
    double temperature_c;
} MPU6050_Attitude;

void MPU6050_Init(void);
void MPU6050_Calibrate(void);
bool MPU6050_Update(void);

void MPU6050_ResetYaw(void);
const MPU6050_Attitude *MPU6050_GetAttitude(void);
void MPU6050_HandleCommand(uint8_t cmd);

#endif