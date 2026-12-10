import { patch } from "@web/core/utils/patch";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";

const MAX_PRODUCTS = 100; // as in Odoo's ProductScreen

/**
 * Comparator for the product grid: favourites first (if enabled), then by quantity sold by this
 * till (if ordering by sales) or by the products' sequence (if ordering by sequence), then by name
 * as in Odoo.
 */
export function productComparator(config, sales) {
    const favoritesFirst = Boolean(config.product_favorites_first);
    const bySales = config.product_order === "sales";
    const bySequence = config.product_order === "sequence";
    return (a, b) => {
        if (favoritesFirst && Boolean(a.is_favorite) !== Boolean(b.is_favorite)) {
            return a.is_favorite ? -1 : 1;
        }
        if (bySales) {
            const diff = (sales[b.id] || 0) - (sales[a.id] || 0);
            if (diff) {
                return diff;
            }
        }
        if (bySequence) {
            const diff = (a.sequence || 0) - (b.sequence || 0);
            if (diff) {
                return diff;
            }
        }
        return a.display_name.localeCompare(b.display_name);
    };
}

patch(ProductScreen.prototype, {
    get productsToDisplay() {
        const products = super.productsToDisplay;
        const config = this.pos.config;
        if (this.searchWord !== "" || (!config.product_favorites_first && config.product_order === "name")) {
            return products; // search keeps Odoo's relevance order
        }
        // Odoo keeps the first 100 products before sorting them by name; sort the whole list first,
        // so that favourites, best sellers and the first products by sequence are never cut off.
        const list = this.pos.selectedCategory?.id
            ? this.getProductsByCategory(this.pos.selectedCategory)
            : this.products;
        const excluded = new Set([
            config.tip_product_id?.id,
            ...(this.pos.hiddenProductIds || []),
            ...(this.pos.session._pos_special_products_ids || []),
        ]);
        const visible = (product) =>
            !excluded.has(product.id) &&
            ("canBeDisplayed" in product ? product.canBeDisplayed : product.available_in_pos);
        return (list || [])
            .filter(visible)
            .sort(productComparator(config, this.pos.session._elite_product_sales || {}))
            .slice(0, MAX_PRODUCTS);
    },
});
