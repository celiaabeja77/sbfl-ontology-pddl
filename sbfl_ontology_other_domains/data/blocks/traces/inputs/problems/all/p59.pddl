(define (problem blocks-59) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b0) (clear b1) (on b5 b0) (on b1 b5) (ontable b2) (clear b2) (ontable b6) (clear b6) (ontable b4) (clear b3) (on b3 b4))
 (:goal (and (on b3 b5) (on b5 b1) (on b1 b6))))
