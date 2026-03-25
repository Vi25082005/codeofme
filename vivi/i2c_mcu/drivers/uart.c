#include "uart.h"

#include "ti_msp_dl_config.h"

static unsigned int UART_GetScaleFactor(int decimals)
{
    unsigned int scale = 1U;

    while (decimals > 0)
    {
        scale *= 10U;
        decimals--;
    }

    return scale;
}

void UART_SendChar(uint8_t c)
{
    while (DL_UART_Main_isTXFIFOFull(UART_0_INST))
    {
    }

    DL_UART_Main_transmitData(UART_0_INST, c);
}

void UART_SendString(const char *str)
{
    while (*str != '\0')
    {
        UART_SendChar((uint8_t)*str);
        str++;
    }
}

void UART_SendInt(int value)
{
    char buffer[12];
    int i = 0;
    bool negative = false;

    if (value < 0)
    {
        negative = true;
        value = -value;
    }

    if (value == 0)
    {
        UART_SendChar('0');
        return;
    }

    while (value > 0)
    {
        buffer[i++] = (char)((value % 10) + '0');
        value /= 10;
    }

    if (negative)
    {
        UART_SendChar('-');
    }

    while (i > 0)
    {
        i--;
        UART_SendChar((uint8_t)buffer[i]);
    }
}

void UART_SendFloat(double value, int decimals)
{
    unsigned int scale;
    int int_part;
    double frac;
    unsigned int dec_part;
    char buffer[10];
    int i;

    if (value < 0)
    {
        UART_SendChar('-');
        value = -value;
    }

    int_part = (int)value;
    frac = value - (double)int_part;
    scale = UART_GetScaleFactor(decimals);
    dec_part = (unsigned int)(frac * (double)scale);

    UART_SendInt(int_part);
    UART_SendChar('.');

    i = 0;
    while ((dec_part > 0U) || (i < decimals))
    {
        buffer[i++] = (char)((dec_part % 10U) + '0');
        dec_part /= 10U;
    }

    while (i > 0)
    {
        i--;
        UART_SendChar((uint8_t)buffer[i]);
    }
}

void UART_SendTelemetry(double roll, double pitch, double yaw, double temperature_c)
{
    UART_SendFloat(roll, 2);
    UART_SendString(", ");
    UART_SendFloat(pitch, 2);
    UART_SendString(", ");
    UART_SendFloat(yaw, 2);
    UART_SendString(", ");
    UART_SendFloat(temperature_c, 1);
    UART_SendString("\r\n");
}

bool UART_ReadByte(uint8_t *value)
{
    if ((value == 0) || DL_UART_Main_isRXFIFOEmpty(UART_0_INST))
    {
        return false;
    }

    *value = DL_UART_Main_receiveData(UART_0_INST);
    return true;
}