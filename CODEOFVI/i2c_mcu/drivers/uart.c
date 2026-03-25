#include "uart.h"
#include "ti_msp_dl_config.h"

/* ================= BASIC ================= */
void UART_SendChar(uint8_t c)
{
    while (DL_UART_Main_isTXFIFOFull(UART_0_INST));
    DL_UART_Main_transmitData(UART_0_INST, c);
}

void UART_SendString(const char *s)
{
    while(*s) UART_SendChar(*s++);
}

/* ================= INT ================= */
void UART_SendInt(int value)
{
    char buf[10];
    int i = 0;

    if (value == 0)
    {
        UART_SendChar('0');
        return;
    }

    if (value < 0)
    {
        UART_SendChar('-');
        value = -value;
    }

    while (value > 0)
    {
        buf[i++] = (value % 10) + '0';
        value /= 10;
    }

    while (i--) UART_SendChar(buf[i]);
}

/* ================= FLOAT ================= */
void UART_SendFloat(double value, int decimals)
{
    if (value < 0)
    {
        UART_SendChar('-');
        value = -value;
    }

    int int_part = (int)value;
    UART_SendInt(int_part);
    UART_SendChar('.');

    double frac = value - int_part;

    for (int i = 0; i < decimals; i++)
    {
        frac *= 10;
        int digit = (int)frac;
        UART_SendChar('0' + digit);
        frac -= digit;
    }
}

/* ================= TELEMETRY ================= */
void UART_SendTelemetry(double r,double p,double y,double t)
{
    UART_SendFloat(r,2); UART_SendString(",");
    UART_SendFloat(p,2); UART_SendString(",");
    UART_SendFloat(y,2); UART_SendString(",");
    UART_SendFloat(t,1);
    UART_SendString("\r\n");
}

void UART_SendAttitude(const MPU6050_Attitude *att)
{
    if(!att) return;

    UART_SendTelemetry(att->roll,
                       att->pitch,
                       att->yaw,
                       att->temperature_c);
}

/* ================= RX ================= */
bool UART_ReadByte(uint8_t *v)
{
    if(!v) return false;
    if(DL_UART_Main_isRXFIFOEmpty(UART_0_INST)) return false;

    *v = DL_UART_Main_receiveData(UART_0_INST);
    return true;
}