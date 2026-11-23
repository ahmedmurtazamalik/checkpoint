"""An explicit source-field rejection does not establish a replacement mode."""
import hashlib
import re
import mwparserfromhell


def genre_label_rejection(data, raw):
    # This literal is a genre accidentally placed in the source modes field.
    # Unknown, qualified, negative or actual mode labels remain unresolved.
    if raw != '[[Role Playing Game]]':
        return None
    boxes=[template for template in mwparserfromhell.parse(data.get('revisionWikitext','')).filter_templates()
           if re.sub(r'[ _]+',' ',str(template.name).strip()).casefold() in
           {'infobox video game','infobox videogame','infobox vg'}]
    if len(boxes)!=1 or not any(str(p.name).strip().casefold() in {'modes','mode'} and str(p.value).strip()==raw
                                for p in boxes[0].params):
        return None
    return {'method':'literal-genre-in-mode-field-v1','sourceUrl':data['sourceUrl'],
            'sourceRevision':data['lastRevisionId'],'sourceSha256':data['revisionWikitextSha256'],
            'sourceField':'Infobox video game.modes','rawValue':raw,
            'fieldSha256':hashlib.sha256(raw.encode()).hexdigest(),
            'classification':'genre-label-not-play-mode'}
