$(document).ready(function() {
    $('a.abstract').click(function() {
        $(this).parent().parent().find(".abstract.hidden").toggleClass('open');
    });
    $('a.bibtex').click(function() {
        $(this).parent().parent().find(".bibtex.hidden").toggleClass('open');
    });
    $('.navbar-nav').find('a').removeClass('waves-effect waves-light');
    // On phones the open menu would otherwise cover the section it just jumped to.
    $('#rxNav a').click(function() {
        $('#rxNav').collapse('hide');
    });
});
