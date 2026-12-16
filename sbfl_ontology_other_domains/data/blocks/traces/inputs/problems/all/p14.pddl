(define (problem blocks-14) (:domain blocks)
 (:objects b0 b1 b2)
 (:init (handempty) (ontable b0) (clear b2) (on b1 b0) (on b2 b1))
 (:goal (and (on b2 b0))))
