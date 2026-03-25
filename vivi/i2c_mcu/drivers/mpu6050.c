#include "mpu6050.h"

#include <math.h>
#include <stdint.h>

#include <core_cm0plus.h>

#include "ti_msp_dl_config.h"

#include "i2c.h"

#define MPU6050_ADDRESS 0x68U
#define MPU6050_FRAME_SIZE 14U
#define MPU6050_REG_PWR_MGMT_1 0x6BU
#define MPU6050_REG_ACCEL_XOUT_H 0x3BU
#define MPU6050_WAKE_VALUE 0x00U
#define MPU6050_CALIBRATION_SAMPLES 1000U
#define MPU6050_CALIBRATION_DELAY_CYCLES 50000U
#define MPU6050_RAD_TO_DEG 57.295779513
#define MPU6050_ACCEL_SCALE 16384.0
#define MPU6050_GYRO_SCALE 131.0
#define MPU6050_COMPLEMENTARY_ALPHA 0.995
#define MPU6050_ACCEL_WEIGHT 0.005
#define MPU6050_YAW_DRIFT_CORRECTION 0.9995
#define MPU6050_CPU_FREQ_MHZ 32.0

typedef struct
{
    MPU6050_Attitude attitude;
    double gyro_x_offset;
    double gyro_y_offset;
    double gyro_z_offset;
    uint32_t last_systick;
} MPU6050_State;

static MPU6050_State mpu6050_state = {0};

static int16_t MPU6050_CombineBytes(uint8_t msb, uint8_t lsb)
{
    return (int16_t)(((uint16_t)msb << 8) | (uint16_t)lsb);
}

static void MPU6050_InitSysTick(void)
{
    SysTick->LOAD = 0x00FFFFFFU;
    SysTick->VAL = 0U;
    SysTick->CTRL = SysTick_CTRL_CLKSOURCE_Msk | SysTick_CTRL_ENABLE_Msk;
}

static double MPU6050_ReadDeltaTime(void)
{
    uint32_t now = SysTick->VAL;
    uint32_t delta_cycles;

    if (now <= mpu6050_state.last_systick)
    {
        delta_cycles = mpu6050_state.last_systick - now;
    }
    else
    {
        delta_cycles = (0x00FFFFFFU - now) + mpu6050_state.last_systick;
    }

    mpu6050_state.last_systick = now;

    return (double)delta_cycles / (MPU6050_CPU_FREQ_MHZ * 1000000.0);
}

static bool MPU6050_ReadFrame(uint8_t frame[MPU6050_FRAME_SIZE])
{
    return I2C_ReadRegisters(
        MPU6050_ADDRESS,
        MPU6050_REG_ACCEL_XOUT_H,
        frame,
        MPU6050_FRAME_SIZE);
}

static double MPU6050_NormalizeYaw(double yaw)
{
    yaw = fmod(yaw, 360.0);

    if (yaw > 180.0)
    {
        yaw -= 360.0;
    }

    if (yaw < -180.0)
    {
        yaw += 360.0;
    }

    return yaw;
}

void MPU6050_Init(void)
{
    MPU6050_InitSysTick();
    (void)I2C_WriteRegister(MPU6050_ADDRESS, MPU6050_REG_PWR_MGMT_1, MPU6050_WAKE_VALUE);
    mpu6050_state.last_systick = SysTick->VAL;
}

void MPU6050_Calibrate(void)
{
    uint8_t frame[MPU6050_FRAME_SIZE];
    double gyro_x_sum = 0.0;
    double gyro_y_sum = 0.0;
    double gyro_z_sum = 0.0;
    uint32_t samples_collected = 0U;
    uint32_t i;

    for (i = 0U; i < MPU6050_CALIBRATION_SAMPLES; i++)
    {
        if (!MPU6050_ReadFrame(frame))
        {
            continue;
        }

        gyro_x_sum += (double)MPU6050_CombineBytes(frame[8], frame[9]);
        gyro_y_sum += (double)MPU6050_CombineBytes(frame[10], frame[11]);
        gyro_z_sum += (double)MPU6050_CombineBytes(frame[12], frame[13]);
        samples_collected++;

        DL_Common_delayCycles(MPU6050_CALIBRATION_DELAY_CYCLES);
    }

    if (samples_collected > 0U)
    {
        mpu6050_state.gyro_x_offset = gyro_x_sum / (double)samples_collected / MPU6050_GYRO_SCALE;
        mpu6050_state.gyro_y_offset = gyro_y_sum / (double)samples_collected / MPU6050_GYRO_SCALE;
        mpu6050_state.gyro_z_offset = gyro_z_sum / (double)samples_collected / MPU6050_GYRO_SCALE;
    }

    mpu6050_state.last_systick = SysTick->VAL;
}

bool MPU6050_Update(void)
{
    uint8_t frame[MPU6050_FRAME_SIZE];
    int16_t accel_x_raw;
    int16_t accel_y_raw;
    int16_t accel_z_raw;
    int16_t temperature_raw;
    int16_t gyro_x_raw;
    int16_t gyro_y_raw;
    int16_t gyro_z_raw;
    double dt;
    double accel_x;
    double accel_y;
    double accel_z;
    double gyro_x;
    double gyro_y;
    double gyro_z;
    double roll_acc;
    double pitch_acc;

    dt = MPU6050_ReadDeltaTime();

    if (!MPU6050_ReadFrame(frame))
    {
        return false;
    }

    accel_x_raw = MPU6050_CombineBytes(frame[0], frame[1]);
    accel_y_raw = MPU6050_CombineBytes(frame[2], frame[3]);
    accel_z_raw = MPU6050_CombineBytes(frame[4], frame[5]);
    temperature_raw = MPU6050_CombineBytes(frame[6], frame[7]);
    gyro_x_raw = MPU6050_CombineBytes(frame[8], frame[9]);
    gyro_y_raw = MPU6050_CombineBytes(frame[10], frame[11]);
    gyro_z_raw = MPU6050_CombineBytes(frame[12], frame[13]);

    accel_x = (double)accel_x_raw / MPU6050_ACCEL_SCALE;
    accel_y = (double)accel_y_raw / MPU6050_ACCEL_SCALE;
    accel_z = (double)accel_z_raw / MPU6050_ACCEL_SCALE;

    gyro_x = ((double)gyro_x_raw / MPU6050_GYRO_SCALE) - mpu6050_state.gyro_x_offset;
    gyro_y = ((double)gyro_y_raw / MPU6050_GYRO_SCALE) - mpu6050_state.gyro_y_offset;
    gyro_z = ((double)gyro_z_raw / MPU6050_GYRO_SCALE) - mpu6050_state.gyro_z_offset;

    roll_acc = atan2(accel_y, accel_z) * MPU6050_RAD_TO_DEG;
    pitch_acc = atan2(-accel_x, sqrt((accel_y * accel_y) + (accel_z * accel_z))) * MPU6050_RAD_TO_DEG;

    mpu6050_state.attitude.roll =
        (MPU6050_COMPLEMENTARY_ALPHA * (mpu6050_state.attitude.roll + (gyro_x * dt))) +
        (MPU6050_ACCEL_WEIGHT * roll_acc);
    mpu6050_state.attitude.pitch =
        (MPU6050_COMPLEMENTARY_ALPHA * (mpu6050_state.attitude.pitch + (gyro_y * dt))) +
        (MPU6050_ACCEL_WEIGHT * pitch_acc);
    mpu6050_state.attitude.yaw += gyro_z * dt;
    mpu6050_state.attitude.yaw *= MPU6050_YAW_DRIFT_CORRECTION;
    mpu6050_state.attitude.yaw = MPU6050_NormalizeYaw(mpu6050_state.attitude.yaw);
    mpu6050_state.attitude.temperature_c = ((double)temperature_raw / 340.0) + 36.53;

    return true;
}

void MPU6050_ResetYaw(void)
{
    mpu6050_state.attitude.yaw = 0.0;
}

const MPU6050_Attitude *MPU6050_GetAttitude(void)
{
    return &mpu6050_state.attitude;
}
