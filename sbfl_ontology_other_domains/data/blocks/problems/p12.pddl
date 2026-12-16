(define (problem blocks-12) (:domain blocks)
 (:objects b0 b1 b2)
 (:init (handempty) (ontable b1) (clear b2) (on b0 b1) (on b2 b0))
 (:goal (and (on b1 b2) (on b2 b0))))
