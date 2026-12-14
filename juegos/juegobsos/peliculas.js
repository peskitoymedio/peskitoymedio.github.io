/**
 * Banco de películas del Juego de Bandas Sonoras de Peskito y Medio.
 * Editar aquí las películas y sus términos de búsqueda en iTunes.
 * Formato JS (en vez de JSON) para que funcione también abriendo el juego
 * desde el filesystem (file://), donde fetch() de un .json queda bloqueado.
 * La clave de cada entrada de previews.js es la consulta que la generó. Si
 * cambias una consulta aquí, el workflow (o generar-previews.py sin argumentos)
 * la detecta y la regenera. Para corregir una pista sin cambiar la consulta:
 *   python3 generar-previews.py --term "texto de la consulta"
 * Para regenerar todas: --forzar.
 */
window.PELICULAS_BSO = [
  {
    "titulo": "Star Wars",
    "consulta": "Star Wars Main Title John Williams"
  },
  {
    "titulo": "Jurassic Park",
    "consulta": "Jurassic Park Orchestra"
  },
  {
    "titulo": "Indiana Jones",
    "consulta": "Raiders March John Williams"
  },
  {
    "titulo": "Harry Potter",
    "consulta": "Hedwig's Theme John Williams"
  },
  {
    "titulo": "E.T.",
    "consulta": "E.T. Flying Theme John Williams"
  },
  {
    "titulo": "Tiburón",
    "consulta": "Jaws Main Title John Williams"
  },
  {
    "titulo": "Regreso al futuro",
    "consulta": "Back to the Future Alan Silvestri"
  },
  {
    "titulo": "Piratas del Caribe",
    "consulta": "He's a Pirate Klaus Badelt"
  },
  {
    "titulo": "Gladiator",
    "consulta": "Now We Are Free Hans Zimmer"
  },
  {
    "titulo": "Origen",
    "consulta": "Time Hans Zimmer Inception"
  },
  {
    "titulo": "Interstellar",
    "consulta": "Cornfield Chase Hans Zimmer"
  },
  {
    "titulo": "El Rey León",
    "consulta": "Lion King Circle of life Carmen Twillie"
  },
  {
    "titulo": "Titanic",
    "consulta": "Titanic Southampton James Horner"
  },
  {
    "titulo": "El Señor de los Anillos",
    "consulta": "Concerning the Hobbit Howard Shore"
  },
  {
    "titulo": "Los Vengadores",
    "consulta": "The Avengers Alan Silvestri"
  },
  {
    "titulo": "Up",
    "consulta": "Married Life Michael Giacchino"
  },
  {
    "titulo": "Rocky",
    "consulta": "Gonna Fly Now Bill Conti"
  },
  {
    "titulo": "Misión Imposible",
    "consulta": "Mission Impossible Theme"
  },
  {
    "titulo": "El Padrino",
    "consulta": "Godfather Waltz Nino Rota"
  },
  {
    "titulo": "Superman",
    "consulta": "Superman March John Williams"
  },
  {
    "titulo": "Toy Story",
    "consulta": "You've Got a Friend in Me Randy Newman"
  },
  {
    "titulo": "Cazafantasmas",
    "consulta": "Ghostbusters Ray Parker"
  },
  {
    "titulo": "Mary Poppins",
    "consulta": "Mary Poppins soundtrack"
  },
  {
    "titulo": "Frozen",
    "consulta": "Let It Go Idina Menzel"
  },
  {
    "titulo": "Dune",
    "consulta": "House Atreides The Dune Sketchbook"
  },
  {
    "titulo": "El bueno, el feo y el malo",
    "consulta": "The Good the Bad and the Ugly Morricone"
  },
  {
    "titulo": "Matrix",
    "consulta": "Clubbed to Death Rob Dougan"
  },
  {
    "titulo": "Amelie",
    "consulta": "Comptine d'un autre été Yann Tiersen"
  },
  {
    "titulo": "Top Gun",
    "consulta": "Top Gun Anthem Harold Faltermeyer"
  },
  {
    "titulo": "Pulp Fiction",
    "consulta": "Misirlou Dick Dale"
  },
  {
    "titulo": "Encanto",
    "consulta": "We Don’t Talk About Bruno (From Encanto)"
  },
  {
    "titulo": "Los Goonies",
    "consulta": "Goonies R Good Enough Cyndi Lauper"
  },
  {
    "titulo": "Cinema Paradiso",
    "consulta": "Cinema Paradiso Love Theme Morricone"
  },
  {
    "titulo": "Avatar",
    "consulta": "I See You Avatar James Horner Orchestra"
  },
  {
    "titulo": "Ratatouille",
    "consulta": "Le Festin Camille"
  },
  {
    "titulo": "Alien, el octavo pasajero",
    "consulta": "Alien Main Title Jerry Goldsmith"
  },
  {
    "titulo": "Blade Runner",
    "consulta": "Blade Runner Main Title Vangelis"
  },
  {
    "titulo": "Terminator",
    "consulta": "The Terminator Theme Brad Fiedel"
  },
  {
    "titulo": "Depredador",
    "consulta": "Predator Main Theme Alan Silvestri"
  },
  {
    "titulo": "RoboCop",
    "consulta": "RoboCop Main Title"
  },
  {
    "titulo": "Gremlins",
    "consulta": "Gremlins Main Title Jerry Goldsmith"
  },
  {
    "titulo": "El gigante de hierro",
    "consulta": "The eye of the storm The Iron Giant (Original Score)"
  },
  {
    "titulo": "Ghost in the Shell",
    "consulta": "Ghost in the Shell Utai Kenji Kawai Original Soundtrack"
  },
  {
    "titulo": "Star Trek",
    "consulta": "Star Trek 2009 Main Theme Michael Giacchino"
  },
  {
    "titulo": "La llegada",
    "consulta": "Arrival Main Theme Johann Johannsson"
  },
  {
    "titulo": "Encuentros en la tercera fase",
    "consulta": "Close Encounters of the Third Kind Main Theme John Williams"
  },
  {
    "titulo": "Men in Black",
    "consulta": "Men in Black Main Theme Danny Elfman"
  },
  {
    "titulo": "Minority Report",
    "consulta": "Minority Report Main Theme John Williams"
  },
  {
    "titulo": "Princesa Mononoke",
    "consulta": "Mononoke Hime Main Theme Joe Hisaishi"
  },
  {
    "titulo": "El viaje de Chihiro",
    "consulta": "El viaje de Chihiro Main Theme Joe Hisaishi"
  },
  {
    "titulo": "Mi vecino Totoro",
    "consulta": "Totoro Main Theme Joe Hisaishi Original Soundtrack"
  },
  {
    "titulo": "El caballero oscuro",
    "consulta": "The Dark Knight Main Theme Hans Zimmer"
  },
  {
    "titulo": "Guardianes de la Galaxia",
    "consulta": "Guardians of the Galaxy Main Theme Tyler Bates"
  },
  {
    "titulo": "Spider-Man: Un nuevo universo",
    "consulta": "Spider-Man Into the Spider-Verse Main Theme Daniel Pemberton"
  },
  {
    "titulo": "Beetlejuice",
    "consulta": "Beetlejuice Main Theme Danny Elfman"
  },
  {
    "titulo": "Pesadilla antes de Navidad",
    "consulta": "The Nightmare Before Christmas This Is Halloween Danny Elfman"
  },
  {
    "titulo": "Los mundos de Coraline",
    "consulta": "Coraline Main Theme Bruno Coulais"
  },
  {
    "titulo": "Cómo entrenar a tu dragón",
    "consulta": "How to Train Your Dragon Main Theme John Powell"
  },
  {
    "titulo": "WALL·E",
    "consulta": "WALL-E Main Theme Thomas Newman"
  },
  {
    "titulo": "Los Increíbles",
    "consulta": "The Incredibles Main Theme Michael Giacchino"
  },
  {
    "titulo": "Big Hero 6",
    "consulta": "Big Hero 6 Main Theme Henry Jackman"
  },
  {
    "titulo": "La princesa prometida",
    "consulta": "The Princess Bride Main Theme Instrumental"
  },
  {
    "titulo": "Dentro del laberinto",
    "consulta": "Labyrinth Main Theme David Bowie Trevor Jones"
  },
  {
    "titulo": "La historia interminable",
    "consulta": "The NeverEnding Story Main Theme Giorgio Moroder"
  },
  {
    "titulo": "Eduardo Manostijeras",
    "consulta": "Edward Scissorhands Main Theme Danny Elfman"
  },
  {
    "titulo": "Abyss",
    "consulta": "The Abyss Main Theme Alan Silvestri"
  },
  {
    "titulo": "El quinto elemento",
    "consulta": "The Fifth Element Main Theme Eric Serra"
  },
  {
    "titulo": "Godzilla",
    "consulta": "Godzilla David Arnold Main "
  },
  {
    "titulo": "Jumanji",
    "consulta": "Jumanji Main Theme James Horner"
  },
  {
    "titulo": "Conan el Bárbaro",
    "consulta": "Conan the Barbarian Main Title Basil Poledouris"
  },
  {
    "titulo": "La sirenita",
    "consulta": "The Little Mermaid Main Title Alan Menken"
  },
  {
    "titulo": "Bailando con lobos",
    "consulta": "Dances with Wolves Main Theme John Barry"
  },
  {
    "titulo": "La bella y la bestia",
    "consulta": "Beauty and the Beast Main Title Alan Menken"
  },
  {
    "titulo": "Aladdín",
    "consulta": "Aladdin Main Theme Alan Menken"
  },
  {
    "titulo": "La lista de Schindler",
    "consulta": "Schindler's List Original Motion Picture Soundtrack John Williams"
  },
  {
    "titulo": "El paciente inglés",
    "consulta": "The English Patient Main Theme Gabriel Yared"
  },
  {
    "titulo": "La vida es bella",
    "consulta": "La vita e bella Main Theme Nicola Piovani"
  },
  {
    "titulo": "Tigre y dragón",
    "consulta": "Crouching Tiger Hidden Dragon Main Theme Tan Dun"
  },
  {
    "titulo": "La La Land",
    "consulta": "La La Land Main Theme Justin Hurwitz"
  },
  {
    "titulo": "La forma del agua",
    "consulta": "The Shape of Water Main Theme Alexandre Desplat"
  },
  {
    "titulo": "Joker",
    "consulta": "Joker Main Theme Hildur Gudnadottir"
  },
  {
    "titulo": "Oppenheimer",
    "consulta": "Oppenheimer Main Theme Ludwig Goransson"
  },
  {
    "titulo": "Cadena perpetua",
    "consulta": "The Shawshank Redemption Main Theme Thomas Newman"
  },
  {
    "titulo": "Proyecto Salvación",
    "consulta": "Project Hail Mary Main Title Daniel Pemberton"
  },
  {
    "titulo": "Tren a Busan",
    "consulta": "Train to Busan Original Soundtrack Jang Young Gyu"
  },
  {
    "titulo": "Your Name",
    "consulta": "Your Name Sparkle Instrumental"
  },
  {
    "titulo": "Vengadores: Endgame",
    "consulta": "Avengers Endgame Main Theme Alan Silvestri"
  },
  {
    "titulo": "Vaiana / Moana",
    "consulta": "Vaiana How Far I'll Go"
  },
  {
    "titulo": "Hamilton",
    "consulta": "Hamilton Main Theme Lin Manuel Miranda"
  },
  {
    "titulo": "Fama",
    "consulta": "Fame Irene Cara"
  },
  {
    "titulo": "Flashdance",
    "consulta": "Flashdance What a Feeling Irene Cara"
  },
  {
    "titulo": "Footloose",
    "consulta": "Footloose Kenny Loggins"
  },
  {
    "titulo": "Dirty Dancing",
    "consulta": "(I've Had) The Time of My Life Dirty Dancing"
  },
  {
    "titulo": "La jungla de cristal",
    "consulta": "Tagaki Dies (From Die Hard)"
  },
  {
    "titulo": "Arma letal",
    "consulta": "Lethal Weapon Main Theme Michael Kamen"
  },
  {
    "titulo": "Instinto básico",
    "consulta": "Basic Instinct Main Theme Jerry Goldsmith"
  },
  {
    "titulo": "Rain Man",
    "consulta": "Rain Man Main Theme Hans Zimmer"
  },
  {
    "titulo": "Scarface",
    "consulta": "Scarface Main Theme Giorgio Moroder"
  },
  {
    "titulo": "El cabo del miedo",
    "consulta": "Cape Fear Main Theme Bernard Herrmann"
  },
  {
    "titulo": "La misión",
    "consulta": "The Mission Gabriel's Oboe Morricone"
  },
  {
    "titulo": "Léon: El profesional",
    "consulta": "Léon Main Theme Eric Serra"
  },
  {
    "titulo": "Uno de los nuestros",
    "consulta": "Look In My Eyes - The Chantels"
  },
  {
    "titulo": "Solo en casa",
    "consulta": "Home Alone John Williams"
  },
  {
    "titulo": "Solo en casa 2",
    "consulta": "Home Alone 2 John Williams"
  },
  {
    "titulo": "Karate Kid",
    "consulta": "The Karate Kid Bill Conti"
  },
  {
    "titulo": "Polar Express",
    "consulta": "Polar Express Main Theme Alan Silvestri"
  },
  {
    "titulo": "Forrest Gump",
    "consulta": "Forrest Gump Main Theme Alan Silvestri"
  },
  {
    "titulo": "La tormenta perfecta",
    "consulta": "There's No Goodbye... Only Love - James Horner"
  },
  {
    "titulo": "Apolo 13",
    "consulta": "Apollo 13 Main Theme James Horner"
  },
  {
    "titulo": "Braveheart",
    "consulta": "Braveheart Main Theme James Horner"
  },
  {
    "titulo": "Una mente maravillosa",
    "consulta": "A Beautiful Mind Main Theme James Horner"
  },
  {
    "titulo": "El viaje de Arlo",
    "consulta": "The good dinosaur ost"
  },
  {
    "titulo": "Robin Hood: Príncipe de ladrones",
    "consulta": "Robin Hood Prince of Thieves Main Theme Michael Kamen"
  },
  {
    "titulo": "El último mohicano",
    "consulta": "The Last of the Mohicans Main Theme Trevor Jones"
  },
  {
    "titulo": "La Roca",
    "consulta": "The Rock Hans Zimmer"
  },
  {
    "titulo": "Armageddon",
    "consulta": "Armageddon Main Theme Trevor Rabin"
  },
  {
    "titulo": "Pearl Harbor",
    "consulta": "Pearl Harbor Main Theme Hans Zimmer"
  },
  {
    "titulo": "La delgada línea roja",
    "consulta": "The Thin Red Line Main Theme Hans Zimmer"
  },
  {
    "titulo": "Black Hawk Derribado",
    "consulta": "Black Hawk Down Main Theme Hans Zimmer"
  },
  {
    "titulo": "El último samurái",
    "consulta": "The Last Samurai Main Theme Hans Zimmer"
  },
  {
    "titulo": "X-Men",
    "consulta": "X-Men 2000 Michael Kamen"
  },
  {
    "titulo": "X-Men: Días del futuro pasado",
    "consulta": "Main Theme · John Ottman, Jeffrey Schindler & American Federation of Musicians X-Men: Days of Future Past - Rogue Cut"
  },
  {
    "titulo": "Logan",
    "consulta": "Logan Main Theme Marco Beltrami"
  },
  {
    "titulo": "Coco",
    "consulta": "Un poco loco Anthony Gonzalez"
  },
  {
    "titulo": "Del Revés",
    "consulta": "Inside Out Michael Giacchino"
  },
  {
    "titulo": "Del Revés 2",
    "consulta": "Inside Out 2 Soundtrack Andrea Datzman"
  },
  {
    "titulo": "Buscando a Nemo",
    "consulta": "Finding Nemo Main Theme Thomas Newman"
  },
  {
    "titulo": "Buscando a Dory",
    "consulta": "Finding Dory Main Theme Thomas Newman"
  },
  {
    "titulo": "Monstruos, S.A.",
    "consulta": "Monsters Inc Main Theme Randy Newman"
  },
  {
    "titulo": "Monstruos University",
    "consulta": "marchfourth gospel"
  },
  {
    "titulo": "Brave",
    "consulta": "Brave Main Theme Patrick Doyle"
  },
  {
    "titulo": "Cars",
    "consulta": "Cars Randy Newman"
  },
  {
    "titulo": "Star Wars: La amenaza fantasma",
    "consulta": "duel of the fates"
  },
  {
    "titulo": "Bichos",
    "consulta": "A Bug's Life Main Theme Randy Newman"
  },
  {
    "titulo": "Shrek",
    "consulta": "Shrek Main Theme Harry Gregson-Williams"
  },
  {
    "titulo": "Shrek 2",
    "consulta": "Shrek 2 Harry Gregson-Williams"
  },
  {
    "titulo": "Madagascar",
    "consulta": "Madagascar Hans Zimmer"
  },
  {
    "titulo": "Los pingüinos de Madagascar",
    "consulta": "Penguins of Madagascar Main Theme Lorne Balfe"
  },
  {
    "titulo": "Kung Fu Panda",
    "consulta": "Oogway Ascends Hans Zimmer"
  },
  {
    "titulo": "Gru, Mi villano favorito 2",
    "consulta": "Despicable Me Main Theme Pharrell Williams"
  },
  {
    "titulo": "Minions",
    "consulta": "Minions Main Theme Heitor Pereira"
  },
  {
    "titulo": "Mascotas",
    "consulta": "The Secret Life of Pets Main Theme Alexandre Desplat"
  },
  {
    "titulo": "Sing",
    "consulta": "Sing Main Theme Joby Talbot"
  },
  {
    "titulo": "Trolls",
    "consulta": "Can't Stop the Feeling Justin Timberlake Trolls"
  },
  {
    "titulo": "Los Croods",
    "consulta": "The Croods Main Theme Alan Silvestri"
  },
  {
    "titulo": "Lluvia de albóndigas",
    "consulta": "Cloudy with a Chance of Meatballs Main Theme Mark Mothersbaugh"
  },
  {
    "titulo": "Carros de fuego",
    "consulta": "Chariots of Fire Vangelis"
  },
  {
    "titulo": "Memorias de África",
    "consulta": "Out of Africa Main Theme John Barry"
  },
  {
    "titulo": "El último emperador",
    "consulta": "The Last Emperor Ryuichi Sakamoto"
  },
  {
    "titulo": "El piano",
    "consulta": "The Piano Michael Nyman"
  },
  {
    "titulo": "Salvar al soldado Ryan",
    "consulta": "Saving Private Ryan Main Theme John Williams"
  },
  {
    "titulo": "El sexto sentido",
    "consulta": "The Sixth Sense James Newton Howard"
  },
  {
    "titulo": "Big Fish",
    "consulta": "Big Fish Main Theme Danny Elfman"
  },
  {
    "titulo": "The Truman Show",
    "consulta": "The Truman Show Soundtrack Burkhard Dallwitz"
  },
  {
    "titulo": "La milla verde",
    "consulta": "The Green Mile Main Theme Thomas Newman"
  },
  {
    "titulo": "American Beauty",
    "consulta": "American Beauty Main Theme Thomas Newman"
  },
  {
    "titulo": "La momia",
    "consulta": "The Mummy Main Theme Jerry Goldsmith"
  },
  {
    "titulo": "Pocahontas",
    "consulta": "Pocahontas Main Theme Alan Menken"
  },
  {
    "titulo": "Mulan",
    "consulta": "Mulan Main Theme Jerry Goldsmith"
  },
  {
    "titulo": "El príncipe de Egipto",
    "consulta": "The Prince of Egypt Suite"
  },
  {
    "titulo": "Fargo",
    "consulta": "Fargo Main Theme Carter Burwell"
  },
  {
    "titulo": "Contact",
    "consulta": "Contact End Credits Alan Silvestri"
  },
  {
    "titulo": "Air Force One",
    "consulta": "Air Force One Main Theme Jerry Goldsmith"
  },
  {
    "titulo": "El aviador",
    "consulta": "The Aviator Main Theme Howard Shore"
  },
  {
    "titulo": "La Pasión de Cristo",
    "consulta": "The Passion of the Christ Main Theme John Debney"
  },
  {
    "titulo": "Atrápame si puedes",
    "consulta": "Catch Me If You Can Soundtrack John Williams"
  },
  {
    "titulo": "Las horas",
    "consulta": "The Hours Main Theme Philip Glass"
  },
  {
    "titulo": "Charlie y la fábrica de chocolate",
    "consulta": "Charlie and the Chocolate Factory Main Theme Danny Elfman"
  },
  {
    "titulo": "Alicia en el país de las maravillas (Live Action)",
    "consulta": "Alice in Wonderland Main Theme Danny Elfman"
  },
  {
    "titulo": "Las crónicas de Narnia",
    "consulta": "The Chronicles of Narnia Main Theme Harry Gregson-Williams"
  },
  {
    "titulo": "Camino a la perdición",
    "consulta": "Road to Perdition Main Theme Thomas Newman"
  },
  {
    "titulo": "El diablo viste de Prada",
    "consulta": "The Devil Wears Prada Main Theme Theodore Shapiro"
  },
  {
    "titulo": "Una noche en el museo",
    "consulta": "Night at the Museum Main Theme Alan Silvestri"
  },
  {
    "titulo": "Encantada",
    "consulta": "Enchanted Alan Menken"
  },
  {
    "titulo": "Mamma Mia!",
    "consulta": "I Have A Dream - Amanda Seyfried"
  },
  {
    "titulo": "Crepúsculo",
    "consulta": "Twilight Carter Burwell"
  },
  {
    "titulo": "Sherlock Holmes",
    "consulta": "Sherlock Holmes Hans Zimmer"
  },
  {
    "titulo": "Tron: Legacy",
    "consulta": "Tron Legacy Main Theme Daft Punk"
  },
  {
    "titulo": "Enredados",
    "consulta": "Tangled Main Theme Alan Menken"
  },
  {
    "titulo": "El discurso del rey",
    "consulta": "The King's Speech Main Theme Alexandre Desplat"
  },
  {
    "titulo": "La red social",
    "consulta": "The Social Network Main Theme Trent Reznor Atticus Ross"
  },
  {
    "titulo": "The Artist",
    "consulta": "The Artist Main Theme Ludovic Bource"
  },
  {
    "titulo": "La invención de Hugo",
    "consulta": "Hugo Main Theme Howard Shore"
  },
  {
    "titulo": "El gran Gatsby",
    "consulta": "The Great Gatsby Main Theme Craig Armstrong"
  },
  {
    "titulo": "Skyfall",
    "consulta": "Skyfall Adele"
  },
  {
    "titulo": "Argo",
    "consulta": "Argo Main Theme Alexandre Desplat"
  },
  {
    "titulo": "La vida de Pi",
    "consulta": "Life of Pi Main Theme Mychael Danna"
  },
  {
    "titulo": "Los juegos del hambre",
    "consulta": "The Hunger Games Horn Of Plenty"
  },
  {
    "titulo": "Rompe Ralph",
    "consulta": "Wreck It Ralph Main Theme Henry Jackman"
  },
  {
    "titulo": "Gravity",
    "consulta": "Shenzou Steven Price Gravity"
  },
  {
    "titulo": "El gran hotel Budapest",
    "consulta": "The Grand Budapest Hotel Main Theme Alexandre Desplat"
  },
  {
    "titulo": "Whiplash",
    "consulta": "Whiplash Main Theme Justin Hurwitz"
  },
  {
    "titulo": "Descifrando Enigma",
    "consulta": "The Imitation Game Main Theme Alexandre Desplat"
  },
  {
    "titulo": "LEGO: La película",
    "consulta": "The Lego Movie Main Theme Mark Mothersbaugh"
  },
  {
    "titulo": "Casablanca",
    "consulta": "Casablanca as time goes by"
  },
  {
    "titulo": "Zootrópolis",
    "consulta": "try everything shakira"
  },
  {
    "titulo": "La Odisea",
    "consulta": "the odyssey goransson"
  },
  {
    "titulo": "Barbie",
    "consulta": "I'm Just Ken"
  },
  {
    "titulo": "Jurassic World",
    "consulta": "Our Rex Is Bigger Than Yours"
  },
  {
    "titulo": "Maléfica",
    "consulta": "Maleficent Main Theme James Newton Howard"
  },
  {
    "titulo": "Tenet",
    "consulta": "FOILS Ludwig Goransson Tenet (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Dumbo (1941)",
    "consulta": "Baby Mine Dumbo Betty Noyes"
  },
  {
    "titulo": "Ben-Hur",
    "consulta": "Ben Hur Chariot Race Ben-Hur Original Motion Picture Soundtrack"
  },
  {
    "titulo": "La Pantera Rosa (1964)",
    "consulta": "The Pink Panther Theme Henry Mancini The Pink Panther Original Soundtrack"
  },
  {
    "titulo": "Victor o Victoria",
    "consulta": "Crazy World Victor / Victoria (Original Motion Picture Soundtrack) [Deluxe Version]"
  },
  {
    "titulo": "Hatari!",
    "consulta": "Baby Elephant Walk Henry Mancini Hatari Original Soundtrack"
  },
  {
    "titulo": "Desayuno con diamantes",
    "consulta": "Moon River Henry Mancini Breakfast at Tiffany's Original Soundtrack"
  },
  {
    "titulo": "Cantando bajo la lluvia",
    "consulta": "Singin in the Rain Gene Kelly Singin in the Rain Original Soundtrack"
  },
  {
    "titulo": "El puente sobre el río Kwai",
    "consulta": "Colonel Bogey March The Bridge on the River Kwai Original Soundtrack"
  },
  {
    "titulo": "Éxodo (1960)",
    "consulta": "Exodus Theme Ernest Gold Exodus Otto Preminger Original Motion Picture Soundtrack"
  },
  {
    "titulo": "Los diez mandamientos",
    "consulta": "The Ten Commandments Main Title Elmer Bernstein The Ten Commandments Original Soundtrack"
  },
  {
    "titulo": "Los siete magníficos (1960)",
    "consulta": "The Magnificent Seven Theme Elmer Bernstein The Magnificent Seven Original Soundtrack"
  },
  {
    "titulo": "Espartaco (1960)",
    "consulta": "Spartacus Main Title Alex North Spartacus Original Soundtrack"
  },
  {
    "titulo": "El Cid",
    "consulta": "El Cid Miklos Rozsa soundtrack"
  },
  {
    "titulo": "West Side Story (1961)",
    "consulta": "america West Side Story Original Motion Picture Soundtrack"
  },
  {
    "titulo": "Lawrence de Arabia",
    "consulta": "Lawrence of Arabia Main Title Maurice Jarre Lawrence of Arabia Original Soundtrack"
  },
  {
    "titulo": "Doctor Zhivago",
    "consulta": "Lara's Theme Maurice Jarre Doctor Zhivago Great Musical Themes from Broadway to Hollywood"
  },
  {
    "titulo": "Nacida libre",
    "consulta": "Born Free Main Title John Barry Born Free Original Motion Picture Soundtrack"
  },
  {
    "titulo": "El planeta de los simios (1968)",
    "consulta": "Planet of the Apes Main Title Jerry Goldsmith Planet of the Apes Original Soundtrack"
  },
  {
    "titulo": "Love Story (1970)",
    "consulta": "Love Story Original Soundtrack Francis Lai"
  },
  {
    "titulo": "Patton",
    "consulta": "Patton Main Title Jerry Goldsmith Patton Original Soundtrack"
  },
  {
    "titulo": "Un mundo de fantasía",
    "consulta": "Pure Imagination Willy Wonka and the Chocolate Factory Original Soundtrack"
  },
  {
    "titulo": "Papillon (1973)",
    "consulta": "Papillon Main Title Jerry Goldsmith Papillon Original Soundtrack"
  },
  {
    "titulo": "Chinatown",
    "consulta": "Chinatown Main Theme Jerry Goldsmith Chinatown Original Soundtrack"
  },
  {
    "titulo": "Alguien voló sobre el nido del cuco",
    "consulta": "One Flew Over the Cuckoo's Nest Main Title Jack Nitzsche Original Soundtrack"
  },
  {
    "titulo": "Barry Lyndon",
    "consulta": "Barry Lyndon Handel Sarabande"
  },
  {
    "titulo": "La profecía (1976)",
    "consulta": "Ave Satani Jerry Goldsmith The Omen Original Soundtrack"
  },
  {
    "titulo": "Taxi Driver",
    "consulta": "Taxi Driver Main Title Bernard Herrmann Taxi Driver Original Soundtrack"
  },
  {
    "titulo": "El expreso de medianoche",
    "consulta": "Midnight Express Theme Giorgio Moroder Midnight Express Original Soundtrack"
  },
  {
    "titulo": "El hombre elefante",
    "consulta": "John Morris Elephant Man main title"
  },
  {
    "titulo": "Ragtime",
    "consulta": "Ragtime Main Title Randy Newman Ragtime Soundtrack from the Motion Picture"
  },
  {
    "titulo": "Oficial y caballero",
    "consulta": "Up Where We Belong Joe Cocker Jennifer Warnes An Officer and a Gentleman Soundtrack"
  },
  {
    "titulo": "Poltergeist (1982)",
    "consulta": "Poltergeist The Calling Jerry Goldsmith Poltergeist Original Soundtrack"
  },
  {
    "titulo": "Annie (1982)",
    "consulta": "Tomorrow Annie Aileen Queen"
  },
  {
    "titulo": "Pasaje a la India",
    "consulta": "A Passage to India The Emotion And The Strength Maurice Jarre"
  },
  {
    "titulo": "Único testigo",
    "consulta": "Witness Main Theme Maurice Jarre Witness Original Soundtrack"
  },
  {
    "titulo": "El imperio del sol",
    "consulta": "Exsultate Justi John Williams Empire of the Sun Original Motion Picture Soundtrack"
  },
  {
    "titulo": "Las brujas de Eastwick",
    "consulta": "The Witches of Eastwick Main Theme John Williams Original Soundtrack"
  },
  {
    "titulo": "Los intocables de Eliot Ness",
    "consulta": "The Untouchables Main Theme Ennio Morricone The Untouchables Original Soundtrack"
  },
  {
    "titulo": "Gorilas en la niebla",
    "consulta": "Gorillas in the Mist Main Theme Maurice Jarre Gorillas in the Mist Original Soundtrack"
  },
  {
    "titulo": "Ghost",
    "consulta": "Ghost soundtrack Unchained Melody Righteous Brothers"
  },
  {
    "titulo": "El príncipe de las mareas",
    "consulta": "The Prince of Tides Main Theme James Newton Howard Original Soundtrack"
  },
  {
    "titulo": "Chaplin",
    "consulta": "Chaplin John Barry soundtrack"
  },
  {
    "titulo": "El cartero (y Pablo Neruda)",
    "consulta": "Mi Manera Luis Bacalov Il Postino Original Motion Picture Soundtrack"
  },
  {
    "titulo": "Sentido y sensibilidad (1995)",
    "consulta": "Weep You No More Sad Fountains Sense and Sensibility"
  },
  {
    "titulo": "El jorobado de Notre Dame",
    "consulta": "The Bells of Notre Dame The Hunchback of Notre Dame David Odgen Stiers"
  },
  {
    "titulo": "El indomable Will Hunting",
    "consulta": "Good Will Hunting (Original Motion Picture Score) Main Title"
  },
  {
    "titulo": "L.A. Confidential",
    "consulta": "Bloody Christmas L.A. Confidential"
  },
  {
    "titulo": "The Full Monty",
    "consulta": "The Full Monty Main Theme Anne Dudley The Full Monty Original Soundtrack"
  },
  {
    "titulo": "Mejor imposible",
    "consulta": "As Good as It Gets Main Theme"
  },
  {
    "titulo": "Shakespeare in Love",
    "consulta": "Shakespeare in Love Main Title Stephen Warbeck"
  },
  {
    "titulo": "Patch Adams",
    "consulta": "Patch Adams Main Theme"
  },
  {
    "titulo": "El violín rojo",
    "consulta": "Anna's Theme The Red Violin"
  },
  {
    "titulo": "Las cenizas de Ángela",
    "consulta": "Angela's Ashes John Williams"
  },
  {
    "titulo": "Las normas de la casa de la sidra",
    "consulta": "The Cider House Rules Main Titles Davis Snell, John Lenehan"
  },
  {
    "titulo": "Chocolat",
    "consulta": "Chocolat Main Titles Rachel Portman Original Motion Picture Soundtrack"
  },
  {
    "titulo": "Malena",
    "consulta": "Malèna (Colonna sonora originale del film)"
  },
  {
    "titulo": "Frida",
    "consulta": "Frida Main Theme Elliot Goldenthal Frida Original Soundtrack"
  },
  {
    "titulo": "El bosque",
    "consulta": "The Village soundtrack James Newton Howard"
  },
  {
    "titulo": "Brokeback Mountain",
    "consulta": "Brokeback Mountain Main Theme Gustavo Santaolalla Original Soundtrack"
  },
  {
    "titulo": "Orgullo y prejuicio",
    "consulta": "Pride and Prejudice 1995 soundtrack"
  },
  {
    "titulo": "Babel",
    "consulta": "Babel film score Santaolalla"
  },
  {
    "titulo": "El laberinto del fauno",
    "consulta": "Pan's Labyrinth - Theme from the Motion Picture (Javier Navarette) - Single"
  },
  {
    "titulo": "Slumdog Millionaire",
    "consulta": "Jai Ho Sukhwinder Singh Slumdog Millionaire"
  },
  {
    "titulo": "1917",
    "consulta": "1917 Main Theme Thomas Newman 1917 Original Motion Picture Soundtrack"
  },
  {
    "titulo": "La muerte tenía un precio",
    "consulta": "For a Few Dollars More Main Theme Ennio Morricone Original Soundtrack"
  },
  {
    "titulo": "Por un puñado de dólares",
    "consulta": "A Fistful of Dollars Main Theme Ennio Morricone Original Soundtrack"
  },
  {
    "titulo": "Psicosis",
    "consulta": "Psycho Prelude Bernard Herrmann Psycho (The Complete Original Motion Picture Score)"
  },
  {
    "titulo": "La gran evasión",
    "consulta": "The Great Escape (From \"The Great Escape\") London Festival Orchestra & Stanley Black The Guns of Navarone - Music from World War II Films"
  },
  {
    "titulo": "Goldfinger",
    "consulta": "Main Title - Goldfinger Shirley Bassey Goldfinger (Original Motion Picture Soundtrack) [Expanded Edition]"
  },
  {
    "titulo": "La noche de Halloween",
    "consulta": "Halloween Theme Main Title John Carpenter Halloween (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Vértigo",
    "consulta": "Prelude and Rooftop Bernard Herrmann Vertigo (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Con la muerte en los talones",
    "consulta": "Overture (Main Title) Bernard Herrmann North By Northwest (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Mars Attacks!",
    "consulta": "Introduction and Main Title (From \"Mars Attacks\") Danny Elfman The Film Music of Danny Elfman"
  },
  {
    "titulo": "En busca del valle encantado",
    "consulta": "If We Hold On Together Diana Ross The Land Before Time (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Fievel y el Nuevo Mundo",
    "consulta": "Somewhere Out There Linda Ronstadt James Ingram An American Tail (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Ready Player One",
    "consulta": "The Oasis Alan Silvestri Ready Player One (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "La cosa",
    "consulta": "Humanity, Pt. 1 Ennio Morricone The Thing (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Érase una vez en América",
    "consulta": "Once Upon a Time in America Ennio Morricone Once Upon a Time in America (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "El resplandor",
    "consulta": "Main Title (The Shining) Wendy Carlos Rachel Elkind The Shining (Selections from the Original Motion Picture Soundtrack) - Single"
  },
  {
    "titulo": "Mulholland Drive",
    "consulta": "Mulholland Drive (Original Motion Picture Soundtrack) - EP"
  },
  {
    "titulo": "Una historia verdadera",
    "consulta": "Rose's Theme Angelo Badalamenti The Straight Story (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Akira",
    "consulta": "KANEDA Geinoh Yamashirogumi AKIRA REMIX"
  },
  {
    "titulo": "El club de la lucha",
    "consulta": "What Is Fight Club? The Dust Brothers Fight Club (Original Motion Picture Score)"
  },
  {
    "titulo": "Requiem por un sueño",
    "consulta": "Lux Aeterna Clint Mansell Requiem for a Dream (Soundtrack from the Motion Picture)"
  },
  {
    "titulo": "Seven",
    "consulta": "The Last Seven Days Howard Shore Seven: Complete Original Score (Collector's Edition)"
  },
  {
    "titulo": "Gattaca",
    "consulta": "The Morrow Michael Nyman Gattaca (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "El silencio de los corderos",
    "consulta": "Main Title Howard Shore The Silence of the Lambs (Soundtrack)"
  },
  {
    "titulo": "Blancanieves y los siete enanitos",
    "consulta": "Whistle While You Work Adriana Caselotti Snow White and the Seven Dwarfs (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "La bella durmiente",
    "consulta": "Once Upon a Dream Mary Costa, Bill Shirley & Sleeping Beauty Chorus Disney's Greatest, Vol. 1"
  },
  {
    "titulo": "Pinocho",
    "consulta": "When You Wish Upon a Star Cliff Edwards & Disney Studio Chorus Pinocchio (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Iron Man",
    "consulta": "Driving with the Top Down London Music Works The Definitive Superhero Themes Collection"
  },
  {
    "titulo": "Capitán América: El primer Vengador",
    "consulta": "Captain America March Alan Silvestri Captain America: The First Avenger (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Thor",
    "consulta": "Earth to Asgard Patrick Doyle Thor (Soundtrack from the Motion Picture)"
  },
  {
    "titulo": "Capitán América: El Soldado de Invierno",
    "consulta": "Taking a Stand Henry Jackman Captain America: The Winter Soldier (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Ant-Man",
    "consulta": "Theme from Ant-Man Christophe Beck Ant-Man (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Capitán América: Civil War",
    "consulta": "Civil War Henry Jackman Captain America: Civil War (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Doctor Strange",
    "consulta": "The Master of the Mystic End Credits Michael Giacchino Doctor Strange (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Spider-Man: Homecoming",
    "consulta": "Spider-Man: Homecoming Suite Michael Giacchino Spider-Man: Homecoming (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Thor: Ragnarok",
    "consulta": "Thor:Ragnarok Mark Mothersbaugh Thor: Ragnarok (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Pantera Negra",
    "consulta": "Wakanda Ludwig Goransson Black Panther (Original Score)"
  },
  {
    "titulo": "Capitana Marvel",
    "consulta": "Captain Marvel Pinar Toprak Captain Marvel (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Shang-Chi y la leyenda de los Diez Anillos",
    "consulta": "Xu Shang-Chi Joel P. West Shang-Chi and the Legend of the Ten Rings (Original Score)"
  },
  {
    "titulo": "Eternals",
    "consulta": "Eternals Theme Ramin Djawadi Eternals (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Doctor Strange en el multiverso de la locura",
    "consulta": "Multiverse of Madness Danny Elfman Doctor Strange in the Multiverse of Madness (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Thunderbolts",
    "consulta": "Thunderbolts* Son Lux Thunderbolts* (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Los 4 Fantásticos: Primeros pasos",
    "consulta": "The Fantastic Four: First Steps Main Theme Extended Version Michael Giacchino"
  },
  {
    "titulo": "The Batman",
    "consulta": "The Batman Michael Giacchino The Batman (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Warcraft: El Origen",
    "consulta": "Warcraft Ramin Djawadi Warcraft (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Náufrago",
    "consulta": "End Credits Cast Away Brussels Philharmonic Alan Silvestri at Film Fest Gent"
  },
  {
    "titulo": "Van Helsing",
    "consulta": "Transylvania 1887 Alan Silvestri Van Helsing (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "Regreso al futuro 3",
    "consulta": "Back to the Future Part III Doubleback Alan Silvestri"
  },
  {
    "titulo": "Creed",
    "consulta": "End Credits - Creed Ludwig Goransson Creed (Original Motion Picture Score)"
  },
  {
    "titulo": "Dinosaurio",
    "consulta": "The Egg Travels James Newton Howard Dinosaur (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "El Protegido",
    "consulta": "The Orange Man James Newton Howard Unbreakable (Original Motion Picture Score)"
  },
  {
    "titulo": "Señales",
    "consulta": "In the Cornfield James Newton Howard Signs (Original Score)"
  },
  {
    "titulo": "King Kong (2005)",
    "consulta": "King Kong James Newton Howard King Kong (Original Motion Picture Soundtrack)"
  },
  {
    "titulo": "La joven del agua",
    "consulta": "Prologue James Newton Howard Lady In the Water"
  }
];
