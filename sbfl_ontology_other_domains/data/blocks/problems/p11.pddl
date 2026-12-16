(define (problem blocks-11) (:domain blocks)
 (:objects b0 b1 b2 b3)
 (:init (handempty) (ontable b2) (clear b2) (ontable b3) (clear b0) (on b0 b3) (ontable b1) (clear b1))
 (:goal (and (on b0 b1))))
