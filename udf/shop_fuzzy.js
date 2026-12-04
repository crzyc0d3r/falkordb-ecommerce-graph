/*
 * A hand-written FalkorDB user-defined function (UDF) library.
 *
 * FalkorDB runs UDFs in an embedded QuickJS engine, so this is plain JavaScript.
 * Each function is exposed to Cypher as <library>.<name>; this file is loaded as
 * the library "shop", so the functions below are callable as
 *
 *     shop.editDistance(a, b)
 *     shop.similar(a, b, maxDistance)
 *
 * This is the "write your own matching logic" path. The FLEX library
 * (https://github.com/FalkorDB/FLEX) ships the same thing – and ~40 more
 * functions – ready made as flex.text.levenshtein / flex.text.jaroWinkler.
 */

function editDistance(a, b) {
    if (a == null) a = "";
    if (b == null) b = "";
    a = String(a).toLowerCase();
    b = String(b).toLowerCase();

    if (a === b) return 0;
    if (a.length === 0) return b.length;
    if (b.length === 0) return a.length;

    // Classic two-row dynamic programme.
    let prev = new Array(b.length + 1);
    let curr = new Array(b.length + 1);
    for (let j = 0; j <= b.length; j++) prev[j] = j;

    for (let i = 1; i <= a.length; i++) {
        curr[0] = i;
        for (let j = 1; j <= b.length; j++) {
            const cost = a[i - 1] === b[j - 1] ? 0 : 1;
            curr[j] = Math.min(
                prev[j] + 1,        // deletion
                curr[j - 1] + 1,    // insertion
                prev[j - 1] + cost  // substitution
            );
        }
        [prev, curr] = [curr, prev];
    }
    return prev[b.length];
}

function similar(a, b, maxDistance) {
    if (maxDistance == null) maxDistance = 2;
    return editDistance(a, b) <= maxDistance;
}

falkor.register('editDistance', editDistance);
falkor.register('similar', similar);
