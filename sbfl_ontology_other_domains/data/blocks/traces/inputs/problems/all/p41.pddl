(define (problem blocks-41) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b1) (clear b0) (on b2 b1) (on b0 b2) (ontable b4) (clear b5) (on b3 b4) (on b5 b3))
 (:goal (and (on b1 b0))))
