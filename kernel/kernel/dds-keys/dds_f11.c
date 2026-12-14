// SPDX-License-Identifier: GPL-2.0
/* Reapply the DDS DT pull-up after board drivers have finished probing.
 * Do not request the line or change its mux, direction or IRQ ownership.
 */
#include <linux/module.h>
#include <linux/of_gpio.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/input-event-codes.h>
#include <linux/pinctrl/consumer.h>
#include <linux/pinctrl/pinconf-generic.h>

#include <linux/platform_device.h>
#include <linux/pinctrl/machine.h>

/* The vendor TLMM provider implements group configuration only. */
static unsigned long bias[] = { PIN_CONF_PACKED(PIN_CONFIG_BIAS_PULL_UP, 1) };
static const struct pinctrl_map keys_map[] = {
    PIN_MAP_CONFIGS_GROUP_DEFAULT("dds-f11-bias", "f000000.pinctrl", "gpio136", bias),
};

static int __init apply_bias(void)
{
    struct platform_device *pdev;
    struct pinctrl *pins;
    int ret = pinctrl_register_mappings(keys_map, ARRAY_SIZE(keys_map));

    if (ret)
        return ret;
    pdev = platform_device_register_simple("dds-f11-bias", -1, NULL, 0);
    if (IS_ERR(pdev)) {
        ret = PTR_ERR(pdev);
    } else {
        pins = pinctrl_get_select_default(&pdev->dev);
        if (IS_ERR(pins))
            ret = PTR_ERR(pins);
        else
            pinctrl_put(pins);
        platform_device_unregister(pdev);
    }
    pinctrl_unregister_mappings(keys_map);
    return ret;
}

static int __init dds_f11_init(void)
{
    struct device_node *key, *cfg;
    struct gpio_desc *desc;
    struct gpio_chip *chip;
    enum of_gpio_flags flags;
    u32 code;
    int gpio, ret;
    bool pullup;

    cfg = of_find_node_by_path("/soc/pinctrl@f000000/func_key/func_key_default/config");
    if (!cfg)
        return -ENODEV;
    pullup = of_property_read_bool(cfg, "bias-pull-up") &&
             of_property_read_bool(cfg, "input-enable") &&
             of_property_match_string(cfg, "pins", "gpio136") >= 0;
    of_node_put(cfg);
    if (!pullup)
        return -EINVAL;
    key = of_find_node_by_path("/soc/gpio_key/f11");
    if (!key)
        return -ENODEV;
    ret = of_property_read_u32(key, "linux,code", &code);
    gpio = of_get_named_gpio_flags(key, "gpios", 0, &flags);
    of_node_put(key);
    if (ret || code != KEY_F11 || gpio < 0 || !(flags & OF_GPIO_ACTIVE_LOW))
        return -EINVAL;
    desc = gpio_to_desc(gpio);
    if (!desc || gpiod_get_direction(desc) != 1)
        return -ENODEV;
    chip = gpiod_to_chip(desc);
    if (!chip || !chip->label || strcmp(chip->label, "f000000.pinctrl") ||
        gpio - chip->base != 136 || !gpiochip_is_requested(chip, 136))
        return -ENODEV;
    ret = apply_bias();
    pr_info("dds-f11: restored DT input pull-up on gpio136, status %d\n", ret);
    return ret;
}
static void __exit dds_f11_exit(void) {}
module_init(dds_f11_init);
module_exit(dds_f11_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("RG DDS factory F11 input bias");
