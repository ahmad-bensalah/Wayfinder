import { makeStyles } from '@material-ui/core';

const useStyles = makeStyles({
  // Explicit size: with width 'auto' the SVG collapses to 0 inside the flex row.
  svg: { width: 30, height: 30, flexShrink: 0 },
});

/** Wayfinder mark: a compass needle pointing the way. */
export const LogoIcon = () => {
  const classes = useStyles();
  return (
    <svg className={classes.svg} viewBox="0 0 96 96" xmlns="http://www.w3.org/2000/svg">
      <title>Wayfinder</title>
      <circle cx="48" cy="48" r="40" fill="none" stroke="#fc6d26" strokeWidth="7" />
      <path d="M48 14 L60 48 L48 82 L36 48 Z" fill="#ffffff" />
      <path d="M48 14 L60 48 L36 48 Z" fill="#fc6d26" />
      <circle cx="48" cy="48" r="5" fill="#2f2a6b" />
    </svg>
  );
};
