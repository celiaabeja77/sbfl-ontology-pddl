(define (problem depot-51) (:domain depot)
 (:objects depot0 - depot distributor0 - distributor truck0 - truck crate0 crate1 - crate pallet0 pallet1 - pallet hoist0 hoist1 - hoist)
 (:init (at truck0 distributor0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at crate0 distributor0) (on crate0 pallet1) (at crate1 distributor0) (on crate1 crate0) (clear pallet0) (clear crate1))
 (:goal (and (on crate1 pallet0) (on crate0 pallet1))))
