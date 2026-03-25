#include <stdint.h>

#include "ti_msp_dl_config.h"
#include "drivers/mpu6050.h"
#include "drivers/uart.h"

static void Init(void)
{
    SYSCFG_DL_init();

    MPU6050_Init();

    UART_SendString("CALIB...\r\n");
    MPU6050_Calibrate();
    UART_SendString("DONE\r\n");
}

static void HandleCommand(void)
{
    uint8_t cmd;

    if (UART_ReadByte(&cmd))
    {
        MPU6050_HandleCommand(cmd);
    }
}

int main(void)
{
    Init();

    while (1)
    {
        HandleCommand();

        if (MPU6050_Update())
        {
            UART_SendAttitude(MPU6050_GetAttitude());

            DL_GPIO_togglePins(GPIO_LEDS_PORT,
                               GPIO_LEDS_USER_LED_1_PIN);
        }

        DL_Common_delayCycles(320000); // ~10ms
    }
}