#include "mpu6050.h"
#include "i2c.h"
#include "ti_msp_dl_config.h"

#include <math.h>

/* ================= DEFINE ================= */
#define MPU6050_ADDRESS 0x68U
#define MPU6050_REG_PWR_MGMT_1 0x6B
#define MPU6050_REG_ACCEL_XOUT_H 0x3B

#define MPU6050_ACCEL_SCALE 16384.0
#define MPU6050_GYRO_SCALE 131.0
#define MPU6050_RAD_TO_DEG 57.295779513

/* ================= STATE ================= */
typedef struct
{
    MPU6050_Attitude att;
    double gx_off, gy_off, gz_off;
} MPU_State;

static MPU_State mpu = {0};

/* ================= HELPER ================= */
static int16_t Combine(uint8_t h, uint8_t l)
{
    return (int16_t)((h << 8) | l);
}

static bool ReadFrame(uint8_t *f)
{
    return I2C_ReadRegisters(MPU6050_ADDRESS,
                             MPU6050_REG_ACCEL_XOUT_H,
                             f,
                             14);
}

/* ================= API ================= */
void MPU6050_Init(void)
{
    I2C_WriteRegister(MPU6050_ADDRESS,
                      MPU6050_REG_PWR_MGMT_1,
                      0x00);
}

void MPU6050_Calibrate(void)
{
    uint8_t f[14];
    double gx=0, gy=0, gz=0;
    int n=0;

    for(int i=0;i<500;i++)
    {
        if(ReadFrame(f))
        {
            gx += Combine(f[8],f[9]);
            gy += Combine(f[10],f[11]);
            gz += Combine(f[12],f[13]);
            n++;
        }
        DL_Common_delayCycles(50000);
    }

    if(n>0)
    {
        mpu.gx_off = gx/n/MPU6050_GYRO_SCALE;
        mpu.gy_off = gy/n/MPU6050_GYRO_SCALE;
        mpu.gz_off = gz/n/MPU6050_GYRO_SCALE;
    }
}

bool MPU6050_Update(void)
{
    uint8_t f[14];
    if(!ReadFrame(f)) return false;

    double ax = Combine(f[0],f[1]) / MPU6050_ACCEL_SCALE;
    double ay = Combine(f[2],f[3]) / MPU6050_ACCEL_SCALE;
    double az = Combine(f[4],f[5]) / MPU6050_ACCEL_SCALE;

    // 🔥 FIX NHIỆT ĐỘ
    int16_t temp_raw = Combine(f[6], f[7]);
    mpu.att.temperature_c = (temp_raw / 340.0) + 36.53;

    double gx = Combine(f[8],f[9]) / MPU6050_GYRO_SCALE - mpu.gx_off;
    double gy = Combine(f[10],f[11]) / MPU6050_GYRO_SCALE - mpu.gy_off;
    double gz = Combine(f[12],f[13]) / MPU6050_GYRO_SCALE - mpu.gz_off;

    mpu.att.roll  = atan2(ay, az) * MPU6050_RAD_TO_DEG;
    mpu.att.pitch = atan2(-ax, sqrt(ay*ay + az*az)) * MPU6050_RAD_TO_DEG;
    mpu.att.yaw  += gz * 0.01;

    return true;
}

void MPU6050_ResetYaw(void)
{
    mpu.att.yaw = 0;
}

const MPU6050_Attitude *MPU6050_GetAttitude(void)
{
    return &mpu.att;
}

void MPU6050_HandleCommand(uint8_t cmd)
{
    if(cmd=='r') MPU6050_ResetYaw();
    if(cmd=='c') MPU6050_Calibrate();
}