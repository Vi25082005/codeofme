#include <stdint.h>

#include "ti_msp_dl_config.h"
#include "drivers/drivers.h"

static void Init(void)
{
    SYSCFG_DL_init();
    MPU6050_Init();

    UART_SendString("CALIBRATING...\r\n");
    MPU6050_Calibrate();
    UART_SendString("CALIB DONE\r\n");
}

static void HandleCommand(void)
{
    uint8_t command;

    if (UART_ReadByte(&command))
    {
        MPU6050_HandleCommand(command);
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
            //DL_GPIO_togglePins(GPIO_LEDS_PORT, GPIO_LEDS_USER_LED_1_PIN);
        }

        DL_Common_delayCycles(16000);
    }
}
