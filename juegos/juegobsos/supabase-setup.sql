-- Ranking del Juego de BSOs de Peskito y Medio.
-- Ejecutar en el SQL Editor del proyecto de Supabase. Es idempotente:
-- se puede volver a ejecutar para actualizar las funciones sin perder datos.

-- pgcrypto aporta hmac() y gen_random_bytes(). En Supabase suele estar ya
-- instalada en el esquema extensions; esto la garantiza.
create extension if not exists pgcrypto with schema extensions;

create table if not exists public.puntuaciones (
  id bigint generated always as identity primary key,
  jugador_id text not null,
  alias text not null check (char_length(btrim(alias)) between 1 and 24),
  puntos integer not null check (puntos between 0 and 1500),
  aciertos integer not null check (aciertos between 0 and 10),
  creado_en timestamptz not null default now()
);

-- Un registro por cada envío, incluso los que no mejoran la marca o se
-- descartan por anti-spam. Es la fuente del contador de partidas.
create table if not exists public.partidas (
  id bigint generated always as identity primary key,
  jugador_id text not null,
  alias text not null,
  puntos integer not null,
  aciertos integer not null,
  creado_en timestamptz not null default now()
);

-- Líder de cada día y de cada semana. Una fila por (periodo, clave) que se
-- actualiza si alguien supera al líder; al cerrar el periodo queda el ganador.
create table if not exists public.victorias (
  periodo text not null check (periodo in ('diario', 'semanal')),
  clave text not null,
  alias text not null,
  puntos integer not null,
  actualizado_en timestamptz not null default now(),
  primary key (periodo, clave)
);

-- Suscripciones Web Push del juego. Sin políticas RLS: solo funciones
-- security definer acceden. El endpoint identifica al dispositivo/navegador.
create table if not exists public.push_suscripciones (
  id bigint generated always as identity primary key,
  player_id text not null,
  alias text not null check (char_length(btrim(alias)) between 1 and 24),
  endpoint text not null unique,
  p256dh text not null,
  auth text not null,
  prefs jsonb not null default '{}'::jsonb,
  enabled boolean not null default true,
  creado_en timestamptz not null default now(),
  actualizado_en timestamptz not null default now()
);

create index if not exists push_suscripciones_alias_idx
  on public.push_suscripciones (lower(btrim(alias))) where enabled;
create index if not exists push_suscripciones_player_idx
  on public.push_suscripciones (player_id) where enabled;

-- Cola de eventos push. La detección solo inserta; el envío lo hace una
-- Edge Function/cron por lotes. dedupe_key evita duplicados y spam.
create table if not exists public.push_eventos (
  id bigint generated always as identity primary key,
  tipo text not null,
  destino_tipo text not null check (destino_tipo in ('broadcast', 'alias')),
  destino_alias text,
  payload jsonb not null default '{}'::jsonb,
  dedupe_key text not null unique,
  estado text not null default 'pendiente' check (estado in ('pendiente', 'enviado', 'error', 'ignorado')),
  intentos integer not null default 0,
  ultimo_error text,
  creado_en timestamptz not null default now(),
  procesado_en timestamptz
);

create index if not exists push_eventos_pendientes_idx
  on public.push_eventos (creado_en asc) where estado = 'pendiente';

create index if not exists puntuaciones_creado_en_idx on public.puntuaciones (creado_en desc);
create index if not exists puntuaciones_jugador_puntos_idx on public.puntuaciones (jugador_id, puntos desc);
create index if not exists puntuaciones_alias_idx on public.puntuaciones (lower(btrim(alias)));
create index if not exists partidas_creado_en_idx on public.partidas (creado_en desc);
create index if not exists victorias_alias_idx on public.victorias (lower(btrim(alias)));

-- El secreto HMAC vive SOLO aquí. RLS sin políticas: ningún cliente puede
-- leerlo; únicamente las funciones security definer lo usan.
create table if not exists public.ranking_secreto (
  id boolean primary key default true check (id),
  valor text not null
);

-- Una sesión por partida. El token se consume una sola vez al enviar la
-- puntuación; finalizada se marca al terminar, aunque no se envíe.
create table if not exists public.sesiones (
  nonce text primary key,
  creado_en timestamptz not null default now(),
  consumida boolean not null default false,
  consumida_en timestamptz
);
alter table public.sesiones add column if not exists finalizada boolean not null default false;
create index if not exists sesiones_creado_en_idx on public.sesiones (creado_en desc);

-- Contadores globales del juego. Una sola fila; RLS sin políticas.
create table if not exists public.estadisticas (
  id boolean primary key default true check (id),
  partidas_jugadas bigint not null default 0,
  actualizado_en timestamptz not null default now()
);

-- Desglose de la partida ganadora: una fila por pregunta. Solo se consulta
-- desde la RPC detalles_partida; el cliente no puede leerla directamente.
create table if not exists public.detalles_partida (
  puntuacion_id bigint not null references public.puntuaciones (id) on delete cascade,
  orden integer not null check (orden between 1 and 10),
  titulo text not null check (char_length(titulo) between 1 and 100),
  acierto boolean not null,
  elegida text,
  ms integer not null check (ms between 0 and 600000),
  primary key (puntuacion_id, orden)
);

-- RLS activo SIN políticas: nadie puede leer ni escribir estas tablas
-- directamente. Todo pasa por las funciones security definer de abajo.
alter table public.puntuaciones enable row level security;
alter table public.partidas enable row level security;
alter table public.victorias enable row level security;
alter table public.ranking_secreto enable row level security;
alter table public.sesiones enable row level security;
alter table public.estadisticas enable row level security;
alter table public.detalles_partida enable row level security;

-- Recalcula quién lidera el día y la semana actuales.
create or replace function public.actualizar_lideres()
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_periodo text;
  v_clave text;
  v_alias text;
  v_puntos integer;
  v_desde timestamptz;
  v_prev_alias text;
begin
  for v_periodo, v_clave, v_desde in
    select 'diario',
           to_char(timezone('Europe/Madrid', now()), 'YYYY-MM-DD'),
           date_trunc('day', timezone('Europe/Madrid', now())) at time zone 'Europe/Madrid'
    union all
    select 'semanal',
           to_char(timezone('Europe/Madrid', now()), 'IYYY-"W"IW'),
           date_trunc('week', timezone('Europe/Madrid', now())) at time zone 'Europe/Madrid'
  loop
    select p.alias, p.puntos
      into v_alias, v_puntos
      from public.puntuaciones p
     where p.creado_en >= v_desde
     order by p.puntos desc, p.creado_en asc
     limit 1;

    if v_alias is not null then
      select v.alias into v_prev_alias
        from public.victorias v
       where v.periodo = v_periodo and v.clave = v_clave;

      insert into public.victorias (periodo, clave, alias, puntos)
      values (v_periodo, v_clave, v_alias, v_puntos)
      on conflict (periodo, clave) do update
        set alias = excluded.alias,
            puntos = excluded.puntos,
            actualizado_en = now();

      -- Top 1 diario/semanal: solo cuando cambia el alias líder.
      if v_prev_alias is distinct from btrim(v_alias) then
        begin
          perform public.push_encolar_evento(
            case when v_periodo = 'diario' then 'top1_diario' else 'top1_semanal' end,
            'broadcast',
            null,
            jsonb_build_object(
              'periodo', v_periodo,
              'clave', v_clave,
              'alias', btrim(v_alias),
              'puntos', v_puntos,
              'alias_anterior', v_prev_alias
            ),
            'top1:' || v_periodo || ':' || v_clave || ':' || lower(btrim(v_alias))
          );
        exception when others then
          raise warning 'push top1 %: %', v_periodo, sqlerrm;
        end;
      end if;
    end if;
  end loop;
end;
$$;

-- Token de sesión: se pide al empezar la partida. La firma HMAC se calcula
-- con un secreto que nunca sale de la base de datos, así que un cliente no
-- puede fabricar tokens ni alterar el nonce. Se limpian sesiones antiguas
-- para que la tabla no crezca en el plan gratuito.
create or replace function public.emitir_token()
returns text
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_nonce text;
  v_emitido bigint;
  v_payload text;
  v_secreto text;
begin
  select valor into v_secreto from public.ranking_secreto where id;
  if v_secreto is null then
    v_secreto := encode(gen_random_bytes(32), 'hex');
    insert into public.ranking_secreto (id, valor) values (true, v_secreto)
      on conflict (id) do nothing;
    select valor into v_secreto from public.ranking_secreto where id;
  end if;

  delete from public.sesiones where creado_en < now() - interval '1 day';

  v_nonce := replace(gen_random_uuid()::text, '-', '') ||
             replace(gen_random_uuid()::text, '-', '');
  v_emitido := (extract(epoch from now()) * 1000)::bigint;
  insert into public.sesiones (nonce, creado_en) values (v_nonce, now());

  v_payload := v_nonce || ':' || v_emitido::text;
  return v_payload || '.' || encode(hmac(v_payload, v_secreto, 'sha256'), 'hex');
end;
$$;

-- Se llama al terminar la décima respuesta, aunque el jugador no envíe su
-- puntuación. Valida el token pero NO lo consume: el envío posterior sigue
-- necesitándolo. Marca la sesión como finalizada una sola vez y suma una
-- partida jugada. Si la sesión ya estaba marcada o ha salido de la ventana,
-- no cuenta dos veces.
create or replace function public.registrar_partida_terminada(p_token text)
returns void
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_payload text;
  v_firma text;
  v_nonce text;
  v_secreto text;
  v_actualizada text;
begin
  if p_token is null or p_token = '' then
    raise exception 'Falta el token de partida';
  end if;
  v_payload := split_part(p_token, '.', 1);
  v_firma := split_part(p_token, '.', 2);
  if v_payload = '' or v_firma = '' then
    raise exception 'Token no válido';
  end if;
  select valor into v_secreto from public.ranking_secreto where id;
  if v_secreto is null then
    raise exception 'Token no válido';
  end if;
  if encode(hmac(v_payload, v_secreto, 'sha256'), 'hex') <> v_firma then
    raise exception 'Token no válido';
  end if;
  v_nonce := split_part(v_payload, ':', 1);

  update public.sesiones
     set finalizada = true
   where nonce = v_nonce
     and not finalizada
     and creado_en <= now() - interval '5 seconds'
     and creado_en >= now() - interval '10 minutes'
  returning nonce into v_actualizada;
  if v_actualizada is null then
    return;
  end if;

  insert into public.estadisticas (id, partidas_jugadas)
  values (true, 1)
  on conflict (id) do update
     set partidas_jugadas = estadisticas.partidas_jugadas + 1,
         actualizado_en = now();
end;
$$;

-- Alta de puntuación. La fecha la pone el servidor; se validan los rangos.
-- El alias (no el navegador) es la identidad: así varias personas pueden
-- jugar desde el mismo ordenador con nombres distintos.
-- Toda llamada válida cuenta como partida. Solo se guarda como marca si
-- supera la mejor del alias en el día actual (hora de España), para que una
-- puntuación peor no sustituya a la mejor de hoy.
-- Devuelve el id de la puntuación que entra en el ranking, o null si la
-- partida no mejora la marca del alias. CREATE OR REPLACE no permite cambiar
-- el tipo de retorno, así que hace falta soltar la firma anterior.
drop function if exists public.registrar_puntuacion(text, text, integer, integer, text, jsonb);

create or replace function public.registrar_puntuacion(
  p_jugador_id text,
  p_alias text,
  p_puntos integer,
  p_aciertos integer,
  p_token text,
  p_detalles jsonb
)
returns bigint
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_payload text;
  v_firma text;
  v_nonce text;
  v_secreto text;
  v_creado timestamptz;
  v_elem jsonb;
  v_titulo text;
  v_acierto boolean;
  v_ms integer;
  v_elegida text;
  v_pts integer;
  v_aciertos_calc integer := 0;
  v_puntos_calc integer := 0;
  v_puntuacion_id bigint;
begin
  if p_jugador_id is null then
    raise exception 'Falta el identificador del jugador';
  end if;
  if char_length(btrim(coalesce(p_alias, ''))) not between 1 and 24 then
    raise exception 'Alias no válido';
  end if;
  if p_puntos is null or p_puntos not between 0 and 1500 then
    raise exception 'Puntuación no válida';
  end if;
  if p_aciertos is null or p_aciertos not between 0 and 10 then
    raise exception 'Número de aciertos no válido';
  end if;
  -- El detalle de la partida es la fuente de la verdad para aciertos y puntos.
  -- Cada acierto vale 100 fijos + round((5000 - ms) / 100) de rapidez, con
  -- ms limitado a 5000. Se usa aritmética exacta (numeric/enteros) para que el
  -- redondeo coincida con el del cliente y no dependa de coma flotante.
  -- Todo esto se valida ANTES de consumir el token o insertar nada.
  if p_detalles is null or jsonb_typeof(p_detalles) <> 'array' then
    raise exception 'Falta el detalle de la partida';
  end if;
  if jsonb_array_length(p_detalles) <> 10 then
    raise exception 'El detalle debe tener 10 respuestas';
  end if;
  for v_elem in select elem from jsonb_array_elements(p_detalles) as t(elem) loop
    v_titulo := nullif(btrim(coalesce(v_elem->>'titulo', '')), '');
    v_acierto := (v_elem->>'acierto')::boolean;
    v_ms := (v_elem->>'ms')::integer;
    v_elegida := nullif(btrim(coalesce(v_elem->>'elegida', '')), '');
    if v_titulo is null or char_length(v_titulo) > 100 then
      raise exception 'Título no válido en el detalle';
    end if;
    if v_acierto is null then
      raise exception 'Acierto no válido en el detalle';
    end if;
    if v_ms is null or v_ms not between 0 and 600000 then
      raise exception 'Tiempo no válido en el detalle';
    end if;
    if v_acierto then
      v_pts := 100 + round((5000 - least(v_ms, 5000))::numeric / 100)::integer;
      v_puntos_calc := v_puntos_calc + v_pts;
      v_aciertos_calc := v_aciertos_calc + 1;
    end if;
  end loop;
  if v_aciertos_calc <> p_aciertos then
    raise exception 'Los aciertos no coinciden con el detalle';
  end if;
  if v_puntos_calc <> p_puntos then
    raise exception 'Los puntos no coinciden con los tiempos del detalle';
  end if;

  -- Verificación del token. La hora se toma de la base de datos, no del
  -- cliente. Mínimo 5 s: con 1 s por pregunta un jugador real tarda ~10 s y
  -- el token se emite antes de cargar el audio. Máximo 10 min.
  if p_token is null or p_token = '' then
    raise exception 'Falta el token de partida';
  end if;
  v_payload := split_part(p_token, '.', 1);
  v_firma := split_part(p_token, '.', 2);
  if v_payload = '' or v_firma = '' then
    raise exception 'Token no válido';
  end if;
  select valor into v_secreto from public.ranking_secreto where id;
  if v_secreto is null then
    raise exception 'Token no válido';
  end if;
  if encode(hmac(v_payload, v_secreto, 'sha256'), 'hex') <> v_firma then
    raise exception 'Token no válido';
  end if;
  v_nonce := split_part(v_payload, ':', 1);

  -- Consumo atómico: un token solo sirve una vez y solo dentro de la ventana.
  update public.sesiones
     set consumida = true, consumida_en = now()
   where nonce = v_nonce
     and not consumida
     and creado_en <= now() - interval '5 seconds'
     and creado_en >= now() - interval '10 minutes'
  returning creado_en into v_creado;
  if v_creado is null then
    raise exception 'Token ya usado o fuera de tiempo';
  end if;

  insert into public.partidas (jugador_id, alias, puntos, aciertos)
  values (p_jugador_id, btrim(p_alias), p_puntos, p_aciertos);

  if exists (
    select 1 from public.puntuaciones
    where lower(btrim(alias)) = lower(btrim(p_alias))
      and timezone('Europe/Madrid', creado_en) >=
          date_trunc('day', timezone('Europe/Madrid', now()))
      and puntos >= p_puntos
  ) then
    return null;
  end if;

  if exists (
    select 1 from public.puntuaciones
    where lower(btrim(alias)) = lower(btrim(p_alias))
      and creado_en > now() - interval '5 seconds'
  ) then
    return null;
  end if;

  insert into public.puntuaciones (jugador_id, alias, puntos, aciertos)
  values (p_jugador_id, btrim(p_alias), p_puntos, p_aciertos)
  returning id into v_puntuacion_id;

  insert into public.detalles_partida (puntuacion_id, orden, titulo, acierto, elegida, ms)
  select v_puntuacion_id,
         t.orden,
         btrim(t.elem->>'titulo'),
         (t.elem->>'acierto')::boolean,
         nullif(btrim(coalesce(t.elem->>'elegida', '')), ''),
         (t.elem->>'ms')::integer
  from jsonb_array_elements(p_detalles) with ordinality as t(elem, orden);

  perform public.actualizar_lideres();

  -- Detección de notificaciones: best-effort. Nunca debe impedir guardar puntos.
  begin
    perform public.push_detectar_eventos_puntuacion(v_puntuacion_id);
  exception when others then
    raise warning 'push_detectar_eventos_puntuacion: %', sqlerrm;
  end;

  return v_puntuacion_id;
end;
$$;

-- Cambios de firma: CREATE OR REPLACE no permite alterar argumentos ni tipo
-- de retorno. Las versiones anteriores no exigían token ni detalle.
drop function if exists public.registrar_puntuacion(text, text, integer, integer);
drop function if exists public.registrar_puntuacion(text, text, integer, integer, text);
drop function if exists public.ranking(text);
drop function if exists public.ranking(text, date);
drop function if exists public.puesto_de(text);
drop function if exists public.puesto_de(text, text);
drop function if exists public.puesto_de(text, text, date);
drop function if exists public.periodos_disponibles(text);
drop function if exists public.ranking_insignias();
drop function if exists public.puesto_de_insignias(text);
drop function if exists public.ranking_poles();
drop function if exists public.puesto_de_poles(text);
drop function if exists public.poles_registradas();
drop function if exists public.total_partidas();

-- Una pole por día (Europe/Madrid): el primer envío válido del día con 5 o
-- más aciertos. Se deriva de partidas, que guarda TODOS los envíos con token
-- válido, no solo los que mejoraron la marca del alias. Se descartan los
-- envíos que el propio registrar_puntuacion() habría rechazado por anti-spam
-- (mismo alias en los 5 segundos anteriores), aunque dejaran fila en partidas.
-- El backfill fue el 24/11/2026: ese día puede haber intentos ≥5 ocultos detrás
-- de un 4-aciertos con 500 puntos o más. A partir del 25/11 todo está completo
-- y `verificada` es siempre true.
create or replace function public.poles_diarias()
returns table (
  clave text,
  fecha date,
  alias_key text,
  alias text,
  puntos integer,
  aciertos integer,
  creado_en timestamptz,
  partida_id bigint,
  verificada boolean
)
language sql
stable
security definer
set search_path = public
as $$
  with validos as (
    select p.*
    from public.partidas p
    where not exists (
      select 1
      from public.puntuaciones ant
      where lower(btrim(ant.alias)) = lower(btrim(p.alias))
        and ant.creado_en < p.creado_en
        and ant.creado_en > p.creado_en - interval '5 seconds'
    )
  ),
  candidatas as (
    select to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD') as clave,
           timezone('Europe/Madrid', p.creado_en)::date as fecha,
           lower(btrim(p.alias)) as alias_key,
           p.alias,
           p.puntos,
           p.aciertos,
           p.creado_en,
           p.id as partida_id,
           row_number() over (
             partition by to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD')
             order by p.creado_en asc, p.id asc
           ) as orden_dia
    from validos p
    where p.aciertos >= 5
  ),
  riesgo as (
    select to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD') as clave,
           min(p.creado_en) as primera_4_alta
    from validos p
    where p.aciertos = 4 and p.puntos >= 500
    group by 1
  )
  select c.clave,
         c.fecha,
         c.alias_key,
         c.alias,
         c.puntos,
         c.aciertos,
         c.creado_en,
         c.partida_id,
         (c.creado_en >= timestamp '2026-11-25 00:00:00+01:00'
          or (c.creado_en >= timestamp '2026-11-24 00:00:00+01:00'
              and (r.primera_4_alta is null or r.primera_4_alta > c.creado_en))) as verificada
  from candidatas c
  left join riesgo r on r.clave = c.clave
  where c.orden_dia = 1;
$$;

revoke all on function public.poles_diarias() from public;

-- Ranking por periodo. Se queda con la MEJOR partida de cada alias, no con
-- la suma, para no premiar a quien más juega. Día y semana en Europe/Madrid.
-- p_fecha permite consultar un día o una semana pasados; null = vigente.
-- Las insignias y la corona se cuentan SOLO hasta el final del periodo elegido.
-- Los trofeos se reconstruyen de puntuaciones, no de victorias (que solo guarda
-- al líder final), con el mismo desempate que actualizar_lideres().
create or replace function public.ranking(
  p_periodo text default 'diario',
  p_fecha date default null
)
returns table (
  puesto bigint,
  alias text,
  puntos integer,
  aciertos integer,
  fecha date,
  victorias_diarias bigint,
  victorias_semanales bigint,
  es_campeon_historico boolean,
  partida_id bigint,
  poles bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with base as (
    -- En semanal la fecha de referencia es siempre el lunes ISO de la semana;
    -- si no, al sumar 6 días para el domingo se cambia de semana.
    select case when p_periodo = 'semanal'
                then date_trunc('week', coalesce(p_fecha, timezone('Europe/Madrid', now())::date)::timestamp)::date
                else coalesce(p_fecha, timezone('Europe/Madrid', now())::date)
           end as fecha
  ),
  limites as (
    select b.fecha,
           (b.fecha + case when p_periodo = 'semanal' then 6 else 0 end)::date as hasta,
           to_char((b.fecha + case when p_periodo = 'semanal' then 6 else 0 end)::date, 'YYYY-MM-DD') as clave_dia,
           to_char((b.fecha + case when p_periodo = 'semanal' then 6 else 0 end)::date, 'IYYY-"W"IW') as clave_sem,
           timezone('Europe/Madrid',
                    (b.fecha + case when p_periodo = 'semanal' then 7 else 1 end)::timestamp
           ) as hasta_ts
    from base b
  ),
  -- Líderes reconstruidos como en actualizar_lideres(): mejor puntuación de
  -- cada día/semana (puntos desc, creado_en asc), cortados al final del
  -- periodo consultado. Así se recuperan líderes que luego perdieron el puesto.
  dia_lideres as (
    select distinct on (to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD'))
           to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD') as clave,
           lower(btrim(p.alias)) as alias
    from public.puntuaciones p cross join limites l
    where p.creado_en < l.hasta_ts
    order by 1, p.puntos desc, p.creado_en asc
  ),
  sem_lideres as (
    select distinct on (to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW'))
           to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW') as clave,
           lower(btrim(p.alias)) as alias
    from public.puntuaciones p cross join limites l
    where p.creado_en < l.hasta_ts
    order by 1, p.puntos desc, p.creado_en asc
  ),
  campeon as (
    select lower(btrim(p.alias)) as clave
    from public.puntuaciones p cross join limites l
    where timezone('Europe/Madrid', p.creado_en)::date <= l.hasta
    order by p.puntos desc, p.creado_en asc
    limit 1
  ),
  -- Igual que trofeos y corona: en una vista pasada se cuentan solo las poles
  -- ganadas hasta el final del periodo consultado.
  poles_hasta as (
    select d.alias_key, count(*) as poles
    from public.poles_diarias() d cross join limites l
    where d.verificada and d.creado_en < l.hasta_ts
    group by d.alias_key
  ),
  filtradas as (
    select p.*
    from public.puntuaciones p cross join limites l
    where (
            p_periodo = 'semanal'
            and to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW') = l.clave_sem
          )
       or (
            p_periodo = 'diario'
            and timezone('Europe/Madrid', p.creado_en)::date = l.fecha
          )
       or p_periodo = 'historico'
  ),
  mejores as (
    select distinct on (lower(btrim(f.alias)))
           f.id, f.alias, f.puntos, f.aciertos, f.creado_en
    from filtradas f
    order by lower(btrim(f.alias)), f.puntos desc, f.creado_en asc
  )
  select row_number() over (order by m.puntos desc, m.creado_en asc) as puesto,
         m.alias,
         m.puntos,
         m.aciertos,
         timezone('Europe/Madrid', m.creado_en)::date as fecha,
         (select count(*) from dia_lideres d cross join limites l
           where d.clave <= l.clave_dia
             and d.alias = lower(btrim(m.alias))) as victorias_diarias,
         (select count(*) from sem_lideres s cross join limites l
           where s.clave <= l.clave_sem
             and s.alias = lower(btrim(m.alias))) as victorias_semanales,
         exists (select 1 from campeon c where c.clave = lower(btrim(m.alias))) as es_campeon_historico,
  m.id as partida_id,
  coalesce((select ph.poles from poles_hasta ph
             where ph.alias_key = lower(btrim(m.alias))), 0) as poles
  from mejores m
  order by m.puntos desc, m.creado_en asc
  limit 50;
$$;

-- Puesto de un alias en el periodo indicado, aunque quede fuera del top 50.
-- Devuelve las mismas columnas que ranking() para reutilizar el detalle.
create or replace function public.puesto_de(
  p_alias text,
  p_periodo text default 'diario',
  p_fecha date default null
)
returns table (
  puesto bigint,
  alias text,
  puntos integer,
  aciertos integer,
  fecha date,
  victorias_diarias bigint,
  victorias_semanales bigint,
  es_campeon_historico boolean,
  partida_id bigint,
  poles bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with base as (
    -- En semanal la fecha de referencia es siempre el lunes ISO de la semana;
    -- si no, al sumar 6 días para el domingo se cambia de semana.
    select case when p_periodo = 'semanal'
                then date_trunc('week', coalesce(p_fecha, timezone('Europe/Madrid', now())::date)::timestamp)::date
                else coalesce(p_fecha, timezone('Europe/Madrid', now())::date)
           end as fecha
  ),
  limites as (
    select b.fecha,
           (b.fecha + case when p_periodo = 'semanal' then 6 else 0 end)::date as hasta,
           to_char((b.fecha + case when p_periodo = 'semanal' then 6 else 0 end)::date, 'YYYY-MM-DD') as clave_dia,
           to_char((b.fecha + case when p_periodo = 'semanal' then 6 else 0 end)::date, 'IYYY-"W"IW') as clave_sem,
           timezone('Europe/Madrid',
                    (b.fecha + case when p_periodo = 'semanal' then 7 else 1 end)::timestamp
           ) as hasta_ts
    from base b
  ),
  -- Líderes reconstruidos como en actualizar_lideres(): mejor puntuación de
  -- cada día/semana (puntos desc, creado_en asc), cortados al final del
  -- periodo consultado. Así se recuperan líderes que luego perdieron el puesto.
  dia_lideres as (
    select distinct on (to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD'))
           to_char(timezone('Europe/Madrid', p.creado_en), 'YYYY-MM-DD') as clave,
           lower(btrim(p.alias)) as alias
    from public.puntuaciones p cross join limites l
    where p.creado_en < l.hasta_ts
    order by 1, p.puntos desc, p.creado_en asc
  ),
  sem_lideres as (
    select distinct on (to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW'))
           to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW') as clave,
           lower(btrim(p.alias)) as alias
    from public.puntuaciones p cross join limites l
    where p.creado_en < l.hasta_ts
    order by 1, p.puntos desc, p.creado_en asc
  ),
  campeon as (
    select lower(btrim(p.alias)) as clave
    from public.puntuaciones p cross join limites l
    where timezone('Europe/Madrid', p.creado_en)::date <= l.hasta
    order by p.puntos desc, p.creado_en asc
    limit 1
  ),
  -- Igual que trofeos y corona: en una vista pasada se cuentan solo las poles
  -- ganadas hasta el final del periodo consultado.
  poles_hasta as (
    select d.alias_key, count(*) as poles
    from public.poles_diarias() d cross join limites l
    where d.verificada and d.creado_en < l.hasta_ts
    group by d.alias_key
  ),
  filtradas as (
    select p.*
    from public.puntuaciones p cross join limites l
    where (
            p_periodo = 'semanal'
            and to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW') = l.clave_sem
          )
       or (
            p_periodo = 'diario'
            and timezone('Europe/Madrid', p.creado_en)::date = l.fecha
          )
       or p_periodo = 'historico'
  ),
  mejores as (
    select distinct on (lower(btrim(f.alias)))
           f.id, f.alias, f.puntos, f.aciertos, f.creado_en
    from filtradas f
    order by lower(btrim(f.alias)), f.puntos desc, f.creado_en asc
  ),
  clasificacion as (
    select row_number() over (order by m.puntos desc, m.creado_en asc) as puesto,
           m.id, m.alias, m.puntos, m.aciertos, m.creado_en
    from mejores m
  )
  select c.puesto,
         c.alias,
         c.puntos,
         c.aciertos,
         timezone('Europe/Madrid', c.creado_en)::date as fecha,
         (select count(*) from dia_lideres d cross join limites l
           where d.clave <= l.clave_dia
             and d.alias = lower(btrim(c.alias))) as victorias_diarias,
         (select count(*) from sem_lideres s cross join limites l
           where s.clave <= l.clave_sem
             and s.alias = lower(btrim(c.alias))) as victorias_semanales,
         exists (select 1 from campeon cam where cam.clave = lower(btrim(c.alias))) as es_campeon_historico,
  c.id as partida_id,
  coalesce((select ph.poles from poles_hasta ph
             where ph.alias_key = lower(btrim(c.alias))), 0) as poles
  from clasificacion c
  where lower(btrim(c.alias)) = lower(btrim(p_alias))
  order by c.puesto
  limit 1;
$$;

-- Días o semanas (lunes) con partidas, para poblar el selector del ranking.
-- Las semanas se agrupan por ISO en Europe/Madrid; clave = YYYY-MM-DD o IYYY-Www.
create or replace function public.periodos_disponibles(p_periodo text default 'diario')
returns table (clave text, fecha date)
language sql
stable
security definer
set search_path = public
as $$
  select distinct to_char(x.d, 'YYYY-MM-DD'), x.d
  from (
    select 'diario' as tipo, timezone('Europe/Madrid', p.creado_en)::date as d
    from public.puntuaciones p
    union all
    select 'semanal', date_trunc('week', timezone('Europe/Madrid', p.creado_en))::date
    from public.puntuaciones p
  ) x
  where x.tipo = p_periodo
  order by 2 desc
  limit 500;
$$;

-- Ranking de insignias: alias con al menos una victoria diaria/semanal, la
-- corona o una pole. Se ordena por semanales, diarias y poles; la mejor marca
-- histórica solo desempata. La "mejor marca" sigue siendo la mejor puntuación
-- histórica del alias, no la de la última victoria ni la de la pole.
create or replace function public.ranking_insignias()
returns table (
  puesto bigint,
  alias text,
  victorias_semanales bigint,
  victorias_diarias bigint,
  puntos integer,
  aciertos integer,
  es_campeon_historico boolean,
  partida_id bigint,
  poles bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with trofeos as (
    select lower(btrim(v.alias)) as clave,
           count(*) filter (where v.periodo = 'semanal') as semanales,
           count(*) filter (where v.periodo = 'diario') as diarias
    from public.victorias v
    group by lower(btrim(v.alias))
  ),
  mejores as (
    select distinct on (lower(btrim(p.alias)))
           lower(btrim(p.alias)) as clave, p.alias, p.puntos, p.aciertos, p.id, p.creado_en
    from public.puntuaciones p
    order by lower(btrim(p.alias)), p.puntos desc, p.creado_en asc
  ),
  campeon as (
    select m.clave
    from mejores m
    order by m.puntos desc, m.creado_en asc
    limit 1
  ),
  poles as (
    select d.alias_key, count(*) as total
    from public.poles_diarias() d
    where d.verificada
    group by d.alias_key
  ),
  clasificados as (
    select t.clave,
           t.semanales,
           t.diarias,
           coalesce(p.total, 0) as poles,
           m.alias,
           m.puntos,
           m.aciertos,
           m.id as partida_id,
           (c.clave is not null) as es_campeon_historico
    from (
      select clave, semanales, diarias from trofeos
      union all
      select c.clave, 0::bigint, 0::bigint from campeon c
      where not exists (select 1 from trofeos t2 where t2.clave = c.clave)
      union all
      select p.alias_key, 0::bigint, 0::bigint from poles p
      where not exists (select 1 from trofeos t2 where t2.clave = p.alias_key)
        and not exists (select 1 from campeon c2 where c2.clave = p.alias_key)
    ) t
    join mejores m on m.clave = t.clave
    left join campeon c on c.clave = t.clave
    left join poles p on p.alias_key = t.clave
  )
  select row_number() over (
           order by c.semanales desc, c.diarias desc, c.poles desc, c.puntos desc
         ) as puesto,
         c.alias,
         c.semanales,
         c.diarias,
         c.puntos,
         c.aciertos,
         c.es_campeon_historico,
         c.partida_id,
         c.poles
  from clasificados c
  order by c.semanales desc, c.diarias desc, c.poles desc, c.puntos desc
  limit 50;
$$;

-- Puesto de un alias en el ranking de insignias, aunque quede fuera del top 50.
create or replace function public.puesto_de_insignias(p_alias text)
returns table (
  puesto bigint,
  alias text,
  victorias_semanales bigint,
  victorias_diarias bigint,
  puntos integer,
  aciertos integer,
  es_campeon_historico boolean,
  partida_id bigint,
  poles bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with trofeos as (
    select lower(btrim(v.alias)) as clave,
           count(*) filter (where v.periodo = 'semanal') as semanales,
           count(*) filter (where v.periodo = 'diario') as diarias
    from public.victorias v
    group by lower(btrim(v.alias))
  ),
  mejores as (
    select distinct on (lower(btrim(p.alias)))
           lower(btrim(p.alias)) as clave, p.alias, p.puntos, p.aciertos, p.id, p.creado_en
    from public.puntuaciones p
    order by lower(btrim(p.alias)), p.puntos desc, p.creado_en asc
  ),
  campeon as (
    select m.clave
    from mejores m
    order by m.puntos desc, m.creado_en asc
    limit 1
  ),
  poles as (
    select d.alias_key, count(*) as total
    from public.poles_diarias() d
    where d.verificada
    group by d.alias_key
  ),
  clasificados as (
    select row_number() over (
             order by t.semanales desc, t.diarias desc,
                      coalesce(p.total, 0) desc, m.puntos desc
           ) as puesto,
           t.clave,
           m.alias,
           t.semanales as victorias_semanales,
           t.diarias as victorias_diarias,
           m.puntos,
           m.aciertos,
           (c.clave is not null) as es_campeon_historico,
           m.id as partida_id,
           coalesce(p.total, 0) as poles
    from (
      select clave, semanales, diarias from trofeos
      union all
      select c.clave, 0::bigint, 0::bigint from campeon c
      where not exists (select 1 from trofeos t2 where t2.clave = c.clave)
      union all
      select p.alias_key, 0::bigint, 0::bigint from poles p
      where not exists (select 1 from trofeos t2 where t2.clave = p.alias_key)
        and not exists (select 1 from campeon c2 where c2.clave = p.alias_key)
    ) t
    join mejores m on m.clave = t.clave
    left join campeon c on c.clave = t.clave
    left join poles p on p.alias_key = t.clave
  )
  select puesto, alias, victorias_semanales, victorias_diarias,
         puntos, aciertos, es_campeon_historico, partida_id, poles
  from clasificados
  where clave = lower(btrim(p_alias))
  order by puesto
  limit 1;
$$;

-- Ranking de poles: se ordena SOLO por número de poles; en empate gana la
-- pole más reciente. No admite fecha: muestra siempre el palmarés vigente.
create or replace function public.ranking_poles()
returns table (
  puesto bigint,
  alias text,
  poles bigint,
  ultima_pole date,
  puntos integer,
  aciertos integer,
  partida_id bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with diarias as (
    select d.*,
           (select p.id from public.puntuaciones p
             where lower(btrim(p.alias)) = d.alias_key
               and p.creado_en = d.creado_en
               and p.puntos = d.puntos
               and p.aciertos = d.aciertos
             order by p.id
             limit 1) as detalle_id
    from public.poles_diarias() d
    where d.verificada
  ),
  agrupadas as (
    select d.alias_key,
           count(*) as poles,
           max(d.creado_en) as ultima_ts,
           (array_agg(d.alias order by d.creado_en desc, d.partida_id desc))[1] as alias,
           (array_agg(d.puntos order by d.creado_en desc, d.partida_id desc))[1] as puntos,
           (array_agg(d.aciertos order by d.creado_en desc, d.partida_id desc))[1] as aciertos,
           (array_agg(d.detalle_id order by d.creado_en desc)
              filter (where d.detalle_id is not null))[1] as partida_id
    from diarias d
    group by d.alias_key
  )
  select row_number() over (
           order by a.poles desc, a.ultima_ts desc, a.alias_key asc
         ) as puesto,
         a.alias,
         a.poles,
         timezone('Europe/Madrid', a.ultima_ts)::date as ultima_pole,
         a.puntos,
         a.aciertos,
         a.partida_id
  from agrupadas a
  order by a.poles desc, a.ultima_ts desc, a.alias_key asc
  limit 50;
$$;

-- Puesto de un alias en el ranking de poles, aunque quede fuera del top 50.
create or replace function public.puesto_de_poles(p_alias text)
returns table (
  puesto bigint,
  alias text,
  poles bigint,
  ultima_pole date,
  puntos integer,
  aciertos integer,
  partida_id bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with diarias as (
    select d.*,
           (select p.id from public.puntuaciones p
             where lower(btrim(p.alias)) = d.alias_key
               and p.creado_en = d.creado_en
               and p.puntos = d.puntos
               and p.aciertos = d.aciertos
             order by p.id
             limit 1) as detalle_id
    from public.poles_diarias() d
    where d.verificada
  ),
  agrupadas as (
    select d.alias_key,
           count(*) as poles,
           max(d.creado_en) as ultima_ts,
           (array_agg(d.alias order by d.creado_en desc, d.partida_id desc))[1] as alias,
           (array_agg(d.puntos order by d.creado_en desc, d.partida_id desc))[1] as puntos,
           (array_agg(d.aciertos order by d.creado_en desc, d.partida_id desc))[1] as aciertos,
           (array_agg(d.detalle_id order by d.creado_en desc)
              filter (where d.detalle_id is not null))[1] as partida_id
    from diarias d
    group by d.alias_key
  )
  select row_number() over (
           order by a.poles desc, a.ultima_ts desc, a.alias_key asc
         ) as puesto,
         a.alias,
         a.poles,
         timezone('Europe/Madrid', a.ultima_ts)::date as ultima_pole,
         a.puntos,
         a.aciertos,
         a.partida_id
  from agrupadas a
  where a.alias_key = lower(btrim(p_alias))
  order by a.poles desc, a.ultima_ts desc, a.alias_key asc
  limit 1;
$$;

-- Historial: una pole por día, la más reciente primero. `verificada` es
-- informativa; las poles dudosas solo pueden afectar al backfill del 24/11.

-- ============================================================
-- Notificaciones push (aditivo, retrocompatible)
-- ============================================================

create or replace function public.push_normalizar_alias(p_alias text)
returns text
language sql
immutable
as $$
  select left(btrim(coalesce(p_alias, '')), 24);
$$;

create or replace function public.push_prefs_default()
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'superado_diario', false,
    'superado_semanal', false,
    'superado_historico', false,
    'top1_diario', false,
    'top1_semanal', false,
    'top1_historico', false,
    'recordatorio_diario', false,
    'recordatorio_pole', false
  );
$$;

create or replace function public.push_prefs_sanear(p_prefs jsonb)
returns jsonb
language sql
immutable
as $$
  select jsonb_object_agg(t.k, coalesce(p_prefs->>t.k = 'true', false))
  from jsonb_object_keys(public.push_prefs_default()) as t(k);
$$;

create or replace function public.push_suscribir(
  p_player_id text,
  p_alias text,
  p_endpoint text,
  p_p256dh text,
  p_auth text,
  p_prefs jsonb default '{}'::jsonb
)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_alias text := public.push_normalizar_alias(p_alias);
  v_prefs jsonb;
begin
  if p_player_id is null or btrim(p_player_id) = '' then
    raise exception 'Falta player_id';
  end if;
  if char_length(btrim(p_player_id)) > 128 then
    raise exception 'player_id demasiado largo';
  end if;
  if char_length(v_alias) = 0 then
    -- Dispositivo sin alias todavía: se usa un valor único para no compartir
    -- avisos personales con otros jugadores. Se sustituye al guardar puntos.
    v_alias := '~' || left(md5(btrim(p_player_id)), 20);
  end if;
  if p_endpoint is null or btrim(p_endpoint) = '' then
    raise exception 'Falta endpoint';
  end if;
  if char_length(btrim(p_endpoint)) > 2048 then
    raise exception 'Endpoint demasiado largo';
  end if;
  -- Solo servicios push conocidos: evita usar el dispatcher como proxy a hosts arbitrarios.
  if p_endpoint !~* '^https://(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|web\.push\.apple\.com|([a-z0-9-]+\.)*(notify\.windows\.com|push\.apple\.com|push\.services\.mozilla\.com))(:[0-9]+)?/' then
    raise exception 'Endpoint push no permitido';
  end if;
  if p_p256dh is null or btrim(p_p256dh) = '' or p_auth is null or btrim(p_auth) = '' then
    raise exception 'Faltan claves de suscripción';
  end if;
  if char_length(btrim(p_p256dh)) > 512 or char_length(btrim(p_auth)) > 512 then
    raise exception 'Claves de suscripción demasiado largas';
  end if;

  v_prefs := public.push_prefs_sanear(p_prefs);

  insert into public.push_suscripciones (
    player_id, alias, endpoint, p256dh, auth, prefs, enabled, actualizado_en
  ) values (
    btrim(p_player_id), v_alias, btrim(p_endpoint), btrim(p_p256dh), btrim(p_auth), v_prefs, true, now()
  )
  on conflict (endpoint) do update
    set player_id = excluded.player_id,
        alias = excluded.alias,
        p256dh = excluded.p256dh,
        auth = excluded.auth,
        prefs = excluded.prefs,
        enabled = true,
        actualizado_en = now();
end;
$$;

create or replace function public.push_actualizar_prefs(
  p_endpoint text,
  p_alias text,
  p_prefs jsonb
)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_alias text := public.push_normalizar_alias(p_alias);
  v_prefs jsonb := public.push_prefs_sanear(p_prefs);
begin
  if p_endpoint is null or btrim(p_endpoint) = '' then
    raise exception 'Falta endpoint';
  end if;
  update public.push_suscripciones
     set prefs = v_prefs,
         alias = case when char_length(v_alias) between 1 and 24 then v_alias else alias end,
         enabled = true,
         actualizado_en = now()
   where endpoint = btrim(p_endpoint);
end;
$$;

-- Sincroniza solo el alias de una suscripción ya existente. Se usa al guardar
-- una puntuación para no pisar las preferencias del servidor con las locales.
create or replace function public.push_actualizar_alias(
  p_endpoint text,
  p_alias text
)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_alias text := public.push_normalizar_alias(p_alias);
begin
  if p_endpoint is null or btrim(p_endpoint) = '' then return; end if;
  if char_length(v_alias) not between 1 and 24 then return; end if;
  update public.push_suscripciones
     set alias = v_alias,
         actualizado_en = now()
   where endpoint = btrim(p_endpoint);
end;
$$;

create or replace function public.push_desactivar(p_endpoint text)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if p_endpoint is null or btrim(p_endpoint) = '' then return; end if;
  update public.push_suscripciones
     set enabled = false, actualizado_en = now()
   where endpoint = btrim(p_endpoint);
end;
$$;

create or replace function public.push_estado(p_endpoint text)
returns jsonb
language sql
stable
security definer
set search_path = public
as $$
  select case when s.endpoint is null then null
              else jsonb_build_object('enabled', s.enabled, 'prefs', s.prefs, 'alias', s.alias)
         end
  from (select 1) x
  left join public.push_suscripciones s on s.endpoint = btrim(coalesce(p_endpoint, ''));
$$;

create or replace function public.push_encolar_evento(
  p_tipo text,
  p_destino_tipo text,
  p_destino_alias text,
  p_payload jsonb,
  p_dedupe_key text
)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if p_dedupe_key is null or btrim(p_dedupe_key) = '' then return; end if;
  insert into public.push_eventos (tipo, destino_tipo, destino_alias, payload, dedupe_key)
  values (
    p_tipo,
    p_destino_tipo,
    case when p_destino_tipo = 'alias' then public.push_normalizar_alias(p_destino_alias) else null end,
    coalesce(p_payload, '{}'::jsonb),
    p_dedupe_key
  )
  on conflict (dedupe_key) do nothing;
end;
$$;

create or replace function public.push_detectar_eventos_puntuacion(p_puntuacion_id bigint)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_p record;
  v_alias text;
  v_alias_key text;
  v_dia date;
  v_semana text;
  v_campeon record;
  v_prev_hist integer;
  v_prev_semana integer;
begin
  select p.id, p.alias, p.puntos, p.aciertos, p.creado_en
    into v_p
    from public.puntuaciones p
   where p.id = p_puntuacion_id;
  if not found then return; end if;

  v_alias := public.push_normalizar_alias(v_p.alias);
  v_alias_key := lower(v_alias);
  v_dia := timezone('Europe/Madrid', v_p.creado_en)::date;
  v_semana := to_char(timezone('Europe/Madrid', v_p.creado_en), 'IYYY-"W"IW');
  -- Mejor marca previa del que anota, sin contar esta puntuación: solo se
  -- avisa cuando la partida mejora de verdad su marca (evita repetir avisos
  -- al reenviar una puntuación igual a la mejor anterior).
  select max(p.puntos) into v_prev_hist
    from public.puntuaciones p
   where lower(btrim(p.alias)) = v_alias_key
     and p.id <> v_p.id;
  select max(p.puntos) into v_prev_semana
    from public.puntuaciones p
   where lower(btrim(p.alias)) = v_alias_key
     and p.id <> v_p.id
     and to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW') = v_semana;
  -- Top 1 histórico: si esta puntuación es la mejor global actual y antes no lo era este alias.
  select lower(btrim(p.alias)) as alias_key, p.alias, p.puntos
    into v_campeon
    from public.puntuaciones p
   where p.id <> v_p.id
   order by p.puntos desc, p.creado_en asc
   limit 1;

  if not found then
    perform public.push_encolar_evento(
      'top1_historico',
      'broadcast',
      null,
      jsonb_build_object('alias', v_alias, 'puntos', v_p.puntos, 'partida_id', v_p.id),
      'top1:historico:' || v_p.id::text
    );
  elsif v_p.puntos > v_campeon.puntos
        and v_campeon.alias_key is distinct from v_alias_key then
    perform public.push_encolar_evento(
      'top1_historico',
      'broadcast',
      null,
      jsonb_build_object('alias', v_alias, 'puntos', v_p.puntos, 'partida_id', v_p.id),
      'top1:historico:' || v_p.id::text
    );
  end if;

  -- Superado en histórico: solo cuando la puntuación es la mejor histórica de
  -- quien anota. Se avisa una vez por cada mejor marca histórica del suscriptor.
  if v_prev_hist is null or v_p.puntos > v_prev_hist then
    insert into public.push_eventos (tipo, destino_tipo, destino_alias, payload, dedupe_key)
    select 'superado_historico', 'alias', s.alias,
           jsonb_build_object('alias_superado', s.alias, 'por_alias', v_alias, 'puntos', v_p.puntos, 'periodo', 'historico'),
           'superado:historico:' || lower(btrim(s.alias)) || ':' || m.puntos::text
    from public.push_suscripciones s
    cross join lateral (
      select max(p.puntos) as puntos
      from public.puntuaciones p
      where lower(btrim(p.alias)) = lower(btrim(s.alias))
    ) m
    where s.enabled and coalesce(s.prefs->>'superado_historico', 'false') = 'true'
      and lower(btrim(s.alias)) <> v_alias_key
      and m.puntos is not null and m.puntos < v_p.puntos
    on conflict (dedupe_key) do nothing;
  end if;

  -- Superado en diario: hasta 5 avisos por alias y día. Cada aviso corresponde
  -- a una nueva marca de otro jugador que deja atrás la mejor marca de hoy.
  -- El sufijo con slot mantiene única la clave y el límite; el prefijo sin el
  -- sufijo también cuenta el evento del formato anterior para no superar 5.
  insert into public.push_eventos (tipo, destino_tipo, destino_alias, payload, dedupe_key)
  select 'superado_diario', 'alias', s.alias,
         jsonb_build_object('alias_superado', s.alias, 'por_alias', v_alias, 'puntos', v_p.puntos, 'fecha', v_dia::text),
         'superado:diario:' || lower(btrim(s.alias)) || ':' || v_dia::text || ':' || c.slot::text
  from public.push_suscripciones s
  cross join lateral (
    select count(*) + 1 as slot
    from public.push_eventos e
    where starts_with(
      e.dedupe_key,
      'superado:diario:' || lower(btrim(s.alias)) || ':' || v_dia::text
    )
  ) c
  where s.enabled and coalesce(s.prefs->>'superado_diario', 'false') = 'true'
    and lower(btrim(s.alias)) <> v_alias_key
    and c.slot <= 5
    and exists (
      select 1
      from (
        select max(p.puntos) as puntos
        from public.puntuaciones p
        where lower(btrim(p.alias)) = lower(btrim(s.alias))
          and timezone('Europe/Madrid', p.creado_en)::date = v_dia
      ) m
      where m.puntos is not null and m.puntos < v_p.puntos
    )
  on conflict (dedupe_key) do nothing;

  -- Superado en semanal: solo cuando la puntuación es la mejor de la semana
  -- de quien anota (la marca que manda en el ranking semanal).
  if v_prev_semana is null or v_p.puntos > v_prev_semana then
    insert into public.push_eventos (tipo, destino_tipo, destino_alias, payload, dedupe_key)
    select 'superado_semanal', 'alias', s.alias,
           jsonb_build_object('alias_superado', s.alias, 'por_alias', v_alias, 'puntos', v_p.puntos, 'semana', v_semana),
           'superado:semanal:' || lower(btrim(s.alias)) || ':' || v_semana
    from public.push_suscripciones s
    where s.enabled and coalesce(s.prefs->>'superado_semanal', 'false') = 'true'
      and lower(btrim(s.alias)) <> v_alias_key
      and exists (
        select 1
        from (
          select max(p.puntos) as puntos
          from public.puntuaciones p
          where lower(btrim(p.alias)) = lower(btrim(s.alias))
            and to_char(timezone('Europe/Madrid', p.creado_en), 'IYYY-"W"IW') = v_semana
        ) m
        where m.puntos is not null and m.puntos < v_p.puntos
      )
      and not exists (
        select 1 from public.push_eventos e
        where e.dedupe_key = 'superado:semanal:' || lower(btrim(s.alias)) || ':' || v_semana
      )
    on conflict (dedupe_key) do nothing;
  end if;
end;
$$;

create or replace function public.push_programar_recordatorios(p_forzar boolean default false)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_dia date := timezone('Europe/Madrid', now())::date;
  v_hora integer := extract(hour from timezone('Europe/Madrid', now()))::integer;
  v_pole boolean;
begin
  -- Pensada para cron horario: solo actúa a las 12:00 y a las 00:00 de Madrid.
  -- El dedupe por día evita repetir aunque el cron se ejecute varias veces.
  if p_forzar or v_hora in (12, 13) then
    insert into public.push_eventos (tipo, destino_tipo, destino_alias, payload, dedupe_key)
    select 'recordatorio_diario', 'alias', s.alias,
           jsonb_build_object('fecha', v_dia::text),
           'recordatorio:diario:' || lower(btrim(s.alias)) || ':' || v_dia::text
    from public.push_suscripciones s
    where s.enabled and coalesce(s.prefs->>'recordatorio_diario', 'false') = 'true'
      and not exists (
        select 1 from public.partidas p
        where lower(btrim(p.alias)) = lower(btrim(s.alias))
          and timezone('Europe/Madrid', p.creado_en)::date = v_dia
      )
    on conflict (dedupe_key) do nothing;
  end if;

  if p_forzar or v_hora in (0, 1) then
    select exists (
      select 1 from public.poles_diarias() d
      where d.fecha = v_dia and d.verificada
    ) into v_pole;

    if not v_pole then
      insert into public.push_eventos (tipo, destino_tipo, destino_alias, payload, dedupe_key)
      select 'recordatorio_pole', 'alias', s.alias,
             jsonb_build_object('fecha', v_dia::text),
             'recordatorio:pole:' || lower(btrim(s.alias)) || ':' || v_dia::text
      from public.push_suscripciones s
      where s.enabled and coalesce(s.prefs->>'recordatorio_pole', 'false') = 'true'
      on conflict (dedupe_key) do nothing;
    end if;
  end if;
end;
$$;


-- RPC de servicio para el dispatcher: marca el evento como enviado/error.
-- No se concede a anon; la Edge Function usa service_role.
create or replace function public.push_registrar_resultado(
  p_id bigint,
  p_estado text,
  p_error text default null
)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  update public.push_eventos
     set estado = case when p_estado in ('enviado','error','ignorado') then p_estado else 'error' end,
         procesado_en = now(),
         intentos = intentos + 1,
         ultimo_error = left(p_error, 500)
   where id = p_id;
end;
$$;

create or replace function public.push_eventos_pendientes(p_limit integer default 100)
returns table (
  id bigint,
  tipo text,
  destino_tipo text,
  destino_alias text,
  payload jsonb,
  creado_en timestamptz
)
language sql
security definer
set search_path = public
as $$
  select e.id, e.tipo, e.destino_tipo, e.destino_alias, e.payload, e.creado_en
  from public.push_eventos e
  where e.estado = 'pendiente'
  order by e.creado_en asc
  limit greatest(1, least(coalesce(p_limit, 100), 500));
$$;

create or replace function public.push_marcar_eventos(p_ids bigint[], p_estado text, p_error text default null)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if p_ids is null or array_length(p_ids, 1) is null then return; end if;
  if p_estado = 'pendiente' then
    -- Reintento best-effort: no eternizar eventos que nunca se pueden enviar.
    update public.push_eventos
       set estado = case when intentos + 1 >= 5 then 'error' else 'pendiente' end,
           intentos = intentos + 1,
           ultimo_error = left(p_error, 500)
     where id = any(p_ids) and estado = 'pendiente';
  else
    update public.push_eventos
       set estado = case when p_estado in ('enviado','error','ignorado') then p_estado else 'error' end,
           procesado_en = now(),
           intentos = intentos + 1,
           ultimo_error = left(p_error, 500)
     where id = any(p_ids);
  end if;
end;
$$;

create or replace function public.push_suscripciones_activas(p_tipo text, p_alias text default null)
returns table (
  endpoint text,
  p256dh text,
  auth text,
  alias text,
  player_id text,
  prefs jsonb
)
language sql
stable
security definer
set search_path = public
as $$
  select s.endpoint, s.p256dh, s.auth, s.alias, s.player_id, s.prefs
  from public.push_suscripciones s
  where s.enabled
    and coalesce(s.prefs->>p_tipo, 'false') = 'true'
    and (p_alias is null or lower(btrim(s.alias)) = lower(btrim(p_alias)));
$$;

create or replace function public.push_limpiar_eventos(p_dias integer default 30)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_dias integer := greatest(1, least(coalesce(p_dias, 30), 365));
begin
  -- Los pendientes demasiado antiguos se descartan; los procesados se borran.
  update public.push_eventos
     set estado = 'ignorado',
         procesado_en = now(),
         ultimo_error = coalesce(ultimo_error, 'Caducado sin dispatcher')
   where estado = 'pendiente'
     and creado_en < now() - (v_dias || ' days')::interval;

  delete from public.push_eventos
   where estado <> 'pendiente'
     and creado_en < now() - (v_dias || ' days')::interval;
end;
$$;
create or replace function public.poles_registradas()
returns table (
  fecha date,
  alias text,
  puntos integer,
  aciertos integer,
  creado_en timestamptz,
  partida_id bigint,
  verificada boolean
)
language sql
stable
security definer
set search_path = public
as $$
  select d.fecha,
         d.alias,
         d.puntos,
         d.aciertos,
         d.creado_en,
         (select p.id from public.puntuaciones p
           where lower(btrim(p.alias)) = d.alias_key
             and p.creado_en = d.creado_en
             and p.puntos = d.puntos
             and p.aciertos = d.aciertos
           order by p.id
           limit 1) as partida_id,
         d.verificada
  from public.poles_diarias() d
  order by d.fecha desc;
$$;

create or replace function public.total_partidas()
returns bigint
language sql
stable
security definer
set search_path = public
as $$
  select count(*) from public.partidas;
$$;

create or replace function public.total_partidas_jugadas()
returns bigint
language sql
stable
security definer
set search_path = public
as $$
  select coalesce((select partidas_jugadas from public.estadisticas where id), 0);
$$;

-- Desglose de una partida del ranking: solo se puede pedir por el id que
-- devuelve ranking(). RLS impide leer la tabla directamente.
create or replace function public.detalles_partida(p_id bigint)
returns table (
  orden integer,
  titulo text,
  acierto boolean,
  elegida text,
  segundos numeric
)
language sql
stable
security definer
set search_path = public
as $$
  select d.orden,
         d.titulo,
         d.acierto,
         d.elegida,
         round(d.ms::numeric / 1000, 2) as segundos
  from public.detalles_partida d
  where d.puntuacion_id = p_id
  order by d.orden;
$$;

-- Datos ya existentes: el contador arranca con las partidas que había, y se
-- calculan los líderes del día y la semana actuales.
insert into public.partidas (jugador_id, alias, puntos, aciertos, creado_en)
select p.jugador_id, p.alias, p.puntos, p.aciertos, p.creado_en
from public.puntuaciones p
where not exists (select 1 from public.partidas);

-- El contador de partidas jugadas arranca en 219, el número de sesiones
-- abiertas al empezar a medirlo. on conflict conserva el valor acumulado
-- cuando el script se vuelve a ejecutar.
insert into public.estadisticas (id, partidas_jugadas)
values (true, 219)
on conflict (id) do nothing;

select public.actualizar_lideres();

revoke all on function public.actualizar_lideres() from public;
revoke all on function public.emitir_token() from public;

revoke all on function public.registrar_puntuacion(text, text, integer, integer, text, jsonb) from public;
revoke all on function public.ranking(text, date) from public;
revoke all on function public.puesto_de(text, text, date) from public;
revoke all on function public.periodos_disponibles(text) from public;
revoke all on function public.ranking_insignias() from public;
revoke all on function public.puesto_de_insignias(text) from public;
revoke all on function public.ranking_poles() from public;
revoke all on function public.puesto_de_poles(text) from public;
revoke all on function public.poles_registradas() from public;
revoke all on function public.total_partidas() from public;
revoke all on function public.total_partidas_jugadas() from public;
revoke all on function public.registrar_partida_terminada(text) from public;
revoke all on function public.detalles_partida(bigint) from public;
revoke all on function public.push_normalizar_alias(text) from public;
revoke all on function public.push_prefs_default() from public;
revoke all on function public.push_prefs_sanear(jsonb) from public;
revoke all on function public.push_suscribir(text, text, text, text, text, jsonb) from public;
revoke all on function public.push_actualizar_prefs(text, text, jsonb) from public;
revoke all on function public.push_actualizar_alias(text, text) from public;
revoke all on function public.push_desactivar(text) from public;
revoke all on function public.push_estado(text) from public;
revoke all on function public.push_encolar_evento(text, text, text, jsonb, text) from public;
revoke all on function public.push_detectar_eventos_puntuacion(bigint) from public;
revoke all on function public.push_programar_recordatorios(boolean) from public;
revoke all on function public.push_eventos_pendientes(integer) from public;
revoke all on function public.push_marcar_eventos(bigint[], text, text) from public;
revoke all on function public.push_suscripciones_activas(text, text) from public;
revoke all on function public.push_registrar_resultado(bigint, text, text) from public;
revoke all on function public.push_limpiar_eventos(integer) from public;

grant execute on function public.emitir_token() to anon, authenticated;
grant execute on function public.registrar_puntuacion(text, text, integer, integer, text, jsonb) to anon, authenticated;
grant execute on function public.ranking(text, date) to anon, authenticated;
grant execute on function public.puesto_de(text, text, date) to anon, authenticated;
grant execute on function public.periodos_disponibles(text) to anon, authenticated;
grant execute on function public.ranking_insignias() to anon, authenticated;
grant execute on function public.puesto_de_insignias(text) to anon, authenticated;
grant execute on function public.ranking_poles() to anon, authenticated;
grant execute on function public.puesto_de_poles(text) to anon, authenticated;
grant execute on function public.poles_registradas() to anon, authenticated;
grant execute on function public.total_partidas() to anon, authenticated;
grant execute on function public.total_partidas_jugadas() to anon, authenticated;
grant execute on function public.registrar_partida_terminada(text) to anon, authenticated;
grant execute on function public.detalles_partida(bigint) to anon, authenticated;
-- Push: solo las RPCs de cliente. Las de dispatch/detección quedan sin grant
-- (las usa service_role/Edge Function o funciones definer internas).
grant execute on function public.push_suscribir(text, text, text, text, text, jsonb) to anon, authenticated;
grant execute on function public.push_actualizar_prefs(text, text, jsonb) to anon, authenticated;
grant execute on function public.push_actualizar_alias(text, text) to anon, authenticated;
grant execute on function public.push_desactivar(text) to anon, authenticated;
grant execute on function public.push_estado(text) to anon, authenticated;

alter table public.push_suscripciones enable row level security;
alter table public.push_eventos enable row level security;

-- La Edge Function usa service_role para leer la cola y las suscripciones.
-- El bloque es condicional para que el script siga siendo ejecutable fuera de Supabase.
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'service_role') then
    execute 'grant execute on function public.push_eventos_pendientes(integer) to service_role';
    execute 'grant execute on function public.push_marcar_eventos(bigint[], text, text) to service_role';
    execute 'grant execute on function public.push_registrar_resultado(bigint, text, text) to service_role';
    execute 'grant execute on function public.push_suscripciones_activas(text, text) to service_role';
    execute 'grant execute on function public.push_programar_recordatorios(boolean) to service_role';
    execute 'grant execute on function public.push_desactivar(text) to service_role';
    execute 'grant execute on function public.push_limpiar_eventos(integer) to service_role';
  end if;
end $$;
