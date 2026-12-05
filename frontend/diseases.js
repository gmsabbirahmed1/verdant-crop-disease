/*
 * Verdant knowledge base.
 *
 * Keys are the display names returned by the API (see DISPLAY_NAMES and
 * DISEASE_MERGE_MAP in backend/disease_api/views.py), lower-cased.
 *
 * modelScore: mAP50 of the trained model for this class on the held-out
 * PlantDoc test split (null = class not present in the test split).
 * Merged classes use the average of their source classes.
 *
 * General guidance only; local regulations and product labels decide which
 * treatments may be used.
 */
(function () {
    const PLANTS = {
        apple:      { name: 'Apple',       emoji: '🍎' },
        pepper:     { name: 'Bell Pepper', emoji: '🫑' },
        blueberry:  { name: 'Blueberry',   emoji: '🫐' },
        cherry:     { name: 'Cherry',      emoji: '🍒' },
        corn:       { name: 'Corn',        emoji: '🌽' },
        grape:      { name: 'Grape',       emoji: '🍇' },
        peach:      { name: 'Peach',       emoji: '🍑' },
        potato:     { name: 'Potato',      emoji: '🥔' },
        raspberry:  { name: 'Raspberry',   emoji: '🌿' },
        soybean:    { name: 'Soybean',     emoji: '🫘' },
        squash:     { name: 'Squash',      emoji: '🎃' },
        strawberry: { name: 'Strawberry',  emoji: '🍓' },
        tomato:     { name: 'Tomato',      emoji: '🍅' },
    };

    const DISEASES = {
        'apple scab': {
            plants: ['apple'], type: 'Fungus', pathogen: 'Venturia inaequalis',
            urgency: 'medium', modelScore: 0.635,
            summary: 'A common fungal disease of apple and crabapple that spreads in cool, wet spring weather. It weakens trees through early leaf drop and leaves scabby marks on the fruit.',
            symptoms: [
                'Olive-green to dark brown, velvety spots on leaves',
                'Spots turn black and scabby; leaves may curl, yellow and drop early',
                'Dark, corky patches on fruit',
            ],
            treatment: [
                'Apply a fungicide labelled for apple scab (e.g. captan, myclobutanil or sulfur), starting at green tip and repeating through wet periods',
                'Remove badly infected leaves and fruit',
            ],
            prevention: [
                'Rake up and destroy or shred fallen leaves in autumn, where the fungus overwinters',
                'Prune to open the canopy so leaves dry quickly',
                'Choose scab-resistant varieties when planting',
            ],
        },
        'apple rust': {
            plants: ['apple'], type: 'Fungus', pathogen: 'Gymnosporangium juniperi-virginianae (cedar-apple rust)',
            urgency: 'medium', modelScore: 0.743,
            summary: 'A rust fungus that needs two hosts: apple and juniper (eastern red cedar). Spores from galls on junipers infect apple leaves in spring.',
            symptoms: [
                'Bright yellow-orange spots on the upper leaf surface',
                'Spots enlarge with a red border; small tube-like growths appear underneath',
                'Heavy infections cause early leaf drop and spotted fruit',
            ],
            treatment: [
                'Apply a fungicide labelled for rust (e.g. myclobutanil) from pink bud until about a month after petal fall',
                'Spores are already inside infected leaves, so sprays protect new growth rather than cure existing spots',
            ],
            prevention: [
                'Remove nearby junipers or cut out the orange-brown galls in late winter',
                'Plant rust-resistant apple varieties',
            ],
        },
        'bell pepper leaf spot': {
            plants: ['pepper'], type: 'Bacterium', pathogen: 'Xanthomonas spp. (bacterial leaf spot)',
            urgency: 'high', modelScore: 0.285,
            summary: 'A bacterial disease spread by splashing water, wet hands and infected seed. It thrives in warm, wet weather and can defoliate plants, exposing fruit to sunscald.',
            symptoms: [
                'Small, water-soaked spots on leaves that turn brown, often with a yellow halo',
                'Spots merge; leaves yellow and drop',
                'Raised, scabby spots on fruit',
            ],
            treatment: [
                'Remove and destroy heavily infected plants',
                'Copper-based sprays can slow the spread, but do not cure infected leaves',
                'Avoid working among plants while they are wet',
            ],
            prevention: [
                'Use certified disease-free seed and transplants',
                'Rotate away from peppers and tomatoes for 2–3 years',
                'Water at the base of plants instead of overhead',
            ],
        },
        'corn gray leaf spot': {
            plants: ['corn'], type: 'Fungus', pathogen: 'Cercospora zeae-maydis',
            urgency: 'medium', modelScore: 0.311,
            summary: 'A fungal disease favoured by warm, humid weather and corn residue left on the field. Severe infections reduce yield by killing leaf area before grain fill.',
            symptoms: [
                'Narrow, rectangular tan to gray lesions that run parallel to the leaf veins',
                'Lesions start on lower leaves and merge, killing whole leaves',
            ],
            treatment: [
                'If the disease reaches the upper leaves before or around tasseling, a foliar fungicide (strobilurin or triazole) can protect yield',
            ],
            prevention: [
                'Plant resistant hybrids',
                'Rotate with a non-host crop and manage residue',
            ],
        },
        'corn leaf blight': {
            plants: ['corn'], type: 'Fungus', pathogen: 'Exserohilum turcicum (northern corn leaf blight)',
            urgency: 'medium', modelScore: 0.856,
            summary: 'A fungal leaf disease that develops in moderate temperatures with long periods of leaf wetness, and survives in corn residue.',
            symptoms: [
                'Long, cigar-shaped, gray-green to tan lesions, 2–15 cm long',
                'Lesions usually appear on lower leaves first and move upward',
            ],
            treatment: [
                'Apply a foliar fungicide if lesions are present on most plants before tasseling',
            ],
            prevention: [
                'Plant resistant hybrids',
                'Rotate crops and bury or remove infected residue',
            ],
        },
        'corn rust': {
            plants: ['corn'], type: 'Fungus', pathogen: 'Puccinia sorghi (common rust)',
            urgency: 'low', modelScore: 0.972,
            summary: 'Common rust is carried long distances by wind-blown spores. Most field corn tolerates it well; sweet corn and susceptible hybrids can lose yield.',
            symptoms: [
                'Small, oval, cinnamon-brown powdery pustules on both leaf surfaces',
                'Spores rub off on your fingers like brown dust',
            ],
            treatment: [
                'Usually no treatment is needed in field corn',
                'For sweet corn or heavy early infections, apply a labelled fungicide at first pustules',
            ],
            prevention: [
                'Plant resistant hybrids and varieties',
            ],
        },
        'late blight': {
            plants: ['potato', 'tomato'], type: 'Water mould (oomycete)', pathogen: 'Phytophthora infestans',
            urgency: 'high', modelScore: 0.371,
            summary: 'The disease behind the Irish potato famine. In cool, wet weather it can destroy potato and tomato plants within days and spreads to nearby gardens and fields on the wind.',
            symptoms: [
                'Large, dark, water-soaked patches on leaves, often starting at the edges',
                'White fuzzy growth on the underside of leaves in humid weather',
                'Brown, greasy-looking lesions on stems, fruit and tubers',
            ],
            treatment: [
                'Act immediately: remove infected plants, bag them and do not compost them',
                'Protect remaining plants with a labelled fungicide (e.g. chlorothalonil, mancozeb or copper)',
                'Warn neighbouring growers; the spores travel far',
            ],
            prevention: [
                'Plant certified disease-free seed potatoes and destroy volunteer plants',
                'Space plants for airflow and water at the base',
                'Choose resistant varieties where available',
            ],
        },
        'early blight': {
            plants: ['potato', 'tomato'], type: 'Fungus', pathogen: 'Alternaria solani / A. linariae',
            urgency: 'medium', modelScore: 0.251,
            summary: 'A very common fungal disease of tomato and potato that starts on older, lower leaves and moves up the plant, especially on stressed plants in warm, humid weather.',
            symptoms: [
                'Brown spots with concentric rings, like a target, often with a yellow halo',
                'Lower leaves turn yellow and drop first',
                'Dark, sunken spots near the stem end of tomato fruit',
            ],
            treatment: [
                'Remove infected lower leaves',
                'Apply a labelled fungicide (e.g. chlorothalonil, mancozeb or copper) every 7–10 days in wet weather',
            ],
            prevention: [
                'Mulch to stop soil splashing onto leaves and water at the base',
                'Rotate crops for 2–3 years away from tomato, potato and eggplant',
                'Stake or cage plants and keep them well fed',
            ],
        },
        'squash powdery mildew': {
            plants: ['squash'], type: 'Fungus', pathogen: 'Podosphaera xanthii',
            urgency: 'low', modelScore: 0.684,
            summary: 'Powdery mildew thrives in warm, dry days with humid nights and does not need wet leaves. It reduces yield and fruit quality by covering the leaves.',
            symptoms: [
                'White, powdery patches on the upper and lower leaf surfaces',
                'Patches spread until leaves turn yellow, then brown and brittle',
            ],
            treatment: [
                'Spray sulfur, potassium bicarbonate, neem oil or horticultural oil at first sign',
                'Remove the worst-affected leaves',
            ],
            prevention: [
                'Plant resistant varieties in full sun',
                'Space plants for good airflow',
            ],
        },
        'tomato septoria leaf spot': {
            plants: ['tomato'], type: 'Fungus', pathogen: 'Septoria lycopersici',
            urgency: 'medium', modelScore: 0.364,
            summary: 'A fungal disease spread by water splashing from infected debris. It defoliates plants from the bottom up, exposing fruit to sunscald.',
            symptoms: [
                'Many small, round spots with dark borders and gray or tan centres',
                'Tiny black dots inside the spots',
                'Starts on lower leaves, which yellow and drop',
            ],
            treatment: [
                'Remove infected leaves as soon as you see them',
                'Apply a labelled fungicide (e.g. chlorothalonil, mancozeb or copper)',
            ],
            prevention: [
                'Mulch and water at the base of plants',
                'Rotate crops and clear plant debris at the end of the season',
            ],
        },
        'tomato bacterial spot': {
            plants: ['tomato'], type: 'Bacterium', pathogen: 'Xanthomonas spp.',
            urgency: 'high', modelScore: 0.447,
            summary: 'A bacterial disease favoured by warm, rainy weather. It spreads by splashing water, tools and infected seed, and damages leaves and fruit.',
            symptoms: [
                'Small, dark, water-soaked spots on leaves, sometimes with a yellow halo',
                'Spots merge and leaves look scorched',
                'Small, raised, scabby spots on fruit',
            ],
            treatment: [
                'Remove infected plants or leaves',
                'Copper sprays (often combined with mancozeb) can slow the spread',
            ],
            prevention: [
                'Use disease-free seed and transplants',
                'Avoid overhead watering and handling wet plants',
                'Rotate away from tomatoes and peppers for 2–3 years',
            ],
        },
        'tomato mosaic virus': {
            plants: ['tomato'], type: 'Virus', pathogen: 'Tomato mosaic virus (Tobamovirus)',
            urgency: 'high', modelScore: 0.576,
            summary: 'A very stable virus that spreads by touch: hands, tools, clothing and infected seed. It can survive for years in plant debris.',
            symptoms: [
                'Light and dark green mottled (mosaic) pattern on leaves',
                'Curled, distorted or fern-like leaves and stunted plants',
                'Uneven ripening of fruit',
            ],
            treatment: [
                'There is no cure: remove and destroy infected plants',
                'Disinfect tools and wash hands after handling infected plants',
            ],
            prevention: [
                'Use resistant varieties and certified seed',
                'Do not use tobacco near plants; the related tobacco mosaic virus spreads the same way',
            ],
        },
        'tomato yellow leaf curl virus': {
            plants: ['tomato'], type: 'Virus', pathogen: 'Tomato yellow leaf curl virus (Begomovirus), spread by whiteflies',
            urgency: 'high', modelScore: 0.569,
            summary: 'A virus carried by the silverleaf whitefly. Plants infected young may produce almost no fruit.',
            symptoms: [
                'Leaves curl upward and turn yellow along the edges',
                'Small, crumpled leaves and stunted, bushy growth',
                'Flowers drop and fruit set is poor',
            ],
            treatment: [
                'There is no cure: remove infected plants, bag them and destroy them',
                'Control whiteflies with yellow sticky traps, insecticidal soap or labelled insecticides',
            ],
            prevention: [
                'Plant resistant varieties',
                'Protect young plants with insect netting and use reflective mulch',
                'Remove weeds that host whiteflies',
            ],
        },
        'tomato leaf mold': {
            plants: ['tomato'], type: 'Fungus', pathogen: 'Passalora fulva (syn. Cladosporium fulvum)',
            urgency: 'medium', modelScore: 0.298,
            summary: 'A fungal disease of humid conditions, most common in greenhouses and high tunnels where air is still and humidity stays above 85%.',
            symptoms: [
                'Pale green to yellow spots on the upper leaf surface',
                'Olive-green to brown velvety mould on the underside below the spots',
                'Leaves wither and drop; fruit is rarely affected',
            ],
            treatment: [
                'Lower the humidity: ventilate, space plants and remove lower leaves',
                'Remove infected leaves and apply a labelled fungicide (e.g. chlorothalonil or copper) if needed',
            ],
            prevention: [
                'Keep greenhouse humidity below 85% and avoid wetting leaves',
                'Grow resistant varieties',
            ],
        },
        'tomato spider mites': {
            plants: ['tomato'], type: 'Pest (mite)', pathogen: 'Tetranychus urticae (two-spotted spider mite)',
            urgency: 'medium', modelScore: null,
            summary: 'Tiny sap-sucking mites that multiply quickly in hot, dry, dusty conditions. Large populations can kill leaves within weeks.',
            symptoms: [
                'Fine yellow or white speckles (stippling) on leaves',
                'Leaves turn bronze or yellow and dry out',
                'Fine webbing on the underside of leaves; tiny moving dots visible with a magnifier',
            ],
            treatment: [
                'Hose the undersides of leaves with a strong spray of water',
                'Apply insecticidal soap, horticultural oil or neem oil, covering leaf undersides',
                'Release predatory mites, or use a labelled miticide for heavy infestations',
            ],
            prevention: [
                'Keep plants well watered and avoid dusty conditions',
                'Avoid broad-spectrum insecticides that kill the mites\' natural predators',
            ],
        },
        'grape black rot': {
            plants: ['grape'], type: 'Fungus', pathogen: 'Guignardia bidwellii',
            urgency: 'high', modelScore: 0.940,
            summary: 'A serious fungal disease in warm, humid climates that can destroy most of the crop by turning berries into hard, black mummies.',
            symptoms: [
                'Small, round, reddish-brown leaf spots with a dark border',
                'Tiny black dots inside the spots',
                'Berries turn brown, then shrivel into hard black mummies',
            ],
            treatment: [
                'Apply a labelled fungicide (e.g. mancozeb, captan or myclobutanil) from early shoot growth until about 4 weeks after bloom',
                'Remove infected leaves and clusters',
            ],
            prevention: [
                'Remove mummified berries and infected canes during winter pruning',
                'Prune and train vines for good airflow and sun',
            ],
        },
    };

    const HEALTHY = {
        'apple leaf (healthy)':      { plant: 'apple',      modelScore: 0.692 },
        'bell pepper leaf (healthy)': { plant: 'pepper',    modelScore: 0.472 },
        'blueberry leaf (healthy)':  { plant: 'blueberry',  modelScore: 0.618 },
        'cherry leaf (healthy)':     { plant: 'cherry',     modelScore: 0.738 },
        'peach leaf (healthy)':      { plant: 'peach',      modelScore: 0.881 },
        'potato leaf (healthy)':     { plant: 'potato',     modelScore: 0.320 },
        'raspberry leaf (healthy)':  { plant: 'raspberry',  modelScore: 0.839 },
        'soybean leaf (healthy)':    { plant: 'soybean',    modelScore: 0.738 },
        'strawberry leaf (healthy)': { plant: 'strawberry', modelScore: 0.904 },
        'tomato leaf (healthy)':     { plant: 'tomato',     modelScore: 0.592 },
        'grape leaf (healthy)':      { plant: 'grape',      modelScore: 0.967 },
    };

    window.VERDANT = { PLANTS, DISEASES, HEALTHY };
})();
